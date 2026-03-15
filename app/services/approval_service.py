# app/services/approval_service.py
# ============================================================
# EduAdmin - Approval Workflow Service
# Handles multi-level approval for:
#   - training_application
#   - research_participation
# ============================================================

from datetime import datetime
from typing import Literal, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, update
from fastapi import HTTPException, status

from app.models.user import User, UserRole
from app.models.training import TrainingApplication, ApplicationStatus
from app.models.research import ResearchParticipant
from app.models.approval import ApprovalWorkflow, ApprovalWorkflowConfig
from app.models.notification import Notification
from app.utils.audit_logger import AuditLogger

# ── Types ────────────────────────────────────────────────────
EntityType = Literal["training_application", "research_participation"]
ActionType = Literal["approve", "reject", "more_info_requested", "escalate", "withdraw"]

# ── Role → max approval level they can action ───────────────
ROLE_LEVEL_MAP: dict[UserRole, int] = {
    UserRole.APPROVER_L1:  1,
    UserRole.APPROVER_L2:  2,
    UserRole.SUPER_ADMIN:  99,  # can action any level
}

# ── Entity status maps ───────────────────────────────────────
APPROVED_STATUS  = "approved"
REJECTED_STATUS  = "rejected"
PENDING_STATUS   = "pending"
REVIEW_STATUS    = "under_review"
INFO_STATUS      = "more_info_required"


class ApprovalService:

    def __init__(self, db: AsyncSession):
        self.db = db
        self.audit = AuditLogger(db)

    # =========================================================
    # PUBLIC: get queue for the current approver
    # =========================================================
    async def get_queue(
        self,
        approver: User,
        page: int = 1,
        per_page: int = 20,
    ) -> dict:
        """
        Returns all pending items the approver is allowed to action,
        filtered by their role level.
        """
        approver_level = ROLE_LEVEL_MAP.get(approver.role)
        if approver_level is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your role does not have approval permissions.",
            )

        results = []

        # ── Training applications ──────────────────────────
        ta_stmt = (
            select(TrainingApplication)
            .where(
                and_(
                    TrainingApplication.status.in_(
                        [PENDING_STATUS, REVIEW_STATUS, INFO_STATUS]
                    ),
                    TrainingApplication.current_approval_level == approver_level
                    if approver_level != 99
                    else True,
                )
            )
            .order_by(TrainingApplication.applied_at.asc())
        )
        ta_rows = (await self.db.execute(ta_stmt)).scalars().all()

        for ta in ta_rows:
            results.append(
                await self._serialize_queue_item("training_application", ta, approver_level)
            )

        # ── Research participations ────────────────────────
        rp_stmt = (
            select(ResearchParticipant)
            .where(
                and_(
                    ResearchParticipant.status == PENDING_STATUS,
                )
            )
            .order_by(ResearchParticipant.joined_at.asc())
        )
        rp_rows = (await self.db.execute(rp_stmt)).scalars().all()

        for rp in rp_rows:
            results.append(
                await self._serialize_queue_item("research_participation", rp, approver_level)
            )

        # ── Paginate in-memory (swap for DB-level if large) ─
        total = len(results)
        start = (page - 1) * per_page
        paginated = results[start : start + per_page]

        return {
            "total": total,
            "page": page,
            "per_page": per_page,
            "items": paginated,
        }

    # =========================================================
    # PUBLIC: process an approval action
    # =========================================================
    async def process_action(
        self,
        entity_type: EntityType,
        entity_id: int,
        action: ActionType,
        approver: User,
        comments: str = "",
    ) -> dict:
        """
        Central dispatcher. Loads the entity, validates the approver
        is allowed to act, then routes to the correct handler.
        """
        # ── Validate approver role ─────────────────────────
        approver_level = ROLE_LEVEL_MAP.get(approver.role)
        if approver_level is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your role does not have approval permissions.",
            )

        # ── Load entity ────────────────────────────────────
        entity = await self._load_entity(entity_type, entity_id)

        # ── Guard: reject/withdraw need a comment ──────────
        if action in ("reject", "more_info_requested") and not comments.strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"A comment is required when action is '{action}'.",
            )

        # ── Guard: check entity is in an actionable state ──
        self._assert_actionable(entity, entity_type)

        # ── Guard: check approver level matches entity level
        if entity_type == "training_application":
            required_level = entity.current_approval_level
        else:
            required_level = 1  # research always starts at L1

        if approver_level != 99 and approver_level != required_level:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"This item requires a Level-{required_level} approver. "
                    f"You are Level-{approver_level}."
                ),
            )

        # ── Route to action handler ────────────────────────
        match action:
            case "approve":
                result = await self._handle_approve(
                    entity_type, entity, approver, approver_level, comments
                )
            case "reject":
                result = await self._handle_reject(
                    entity_type, entity, approver, approver_level, comments
                )
            case "more_info_requested":
                result = await self._handle_more_info(
                    entity_type, entity, approver, approver_level, comments
                )
            case "escalate":
                result = await self._handle_escalate(
                    entity_type, entity, approver, approver_level, comments
                )
            case "withdraw":
                result = await self._handle_withdraw(
                    entity_type, entity, approver, comments
                )
            case _:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Unknown action '{action}'.",
                )

        # ── Log the action to approval_workflows ──────────
        log_entry = ApprovalWorkflow(
            entity_type=entity_type,
            entity_id=entity_id,
            approver_id=approver.id,
            approval_level=approver_level,
            action=action,
            comments=comments,
            actioned_at=datetime.utcnow(),
        )
        self.db.add(log_entry)

        # ── Audit log ──────────────────────────────────────
        await self.audit.log(
            user_id=approver.id,
            action=f"APPROVAL_{action.upper()}",
            entity_type=entity_type,
            entity_id=entity_id,
            description=f"{approver.email} actioned '{action}' on {entity_type} #{entity_id}",
        )

        await self.db.flush()
        return result

    # =========================================================
    # PUBLIC: full history for one entity
    # =========================================================
    async def get_history(
        self,
        entity_type: EntityType,
        entity_id: int,
    ) -> list[dict]:
        stmt = (
            select(ApprovalWorkflow)
            .where(
                and_(
                    ApprovalWorkflow.entity_type == entity_type,
                    ApprovalWorkflow.entity_id == entity_id,
                )
            )
            .order_by(ApprovalWorkflow.actioned_at.asc())
        )
        rows = (await self.db.execute(stmt)).scalars().all()

        history = []
        for row in rows:
            approver = await self.db.get(User, row.approver_id)
            history.append(
                {
                    "id": row.id,
                    "action": row.action,
                    "approval_level": row.approval_level,
                    "comments": row.comments,
                    "actioned_at": row.actioned_at.isoformat(),
                    "approver": {
                        "id": approver.id,
                        "email": approver.email,
                        "role": approver.role,
                    }
                    if approver
                    else None,
                }
            )
        return history

    # =========================================================
    # PRIVATE: action handlers
    # =========================================================

    async def _handle_approve(
        self,
        entity_type: EntityType,
        entity,
        approver: User,
        approver_level: int,
        comments: str,
    ) -> dict:
        """
        Approve at the current level.
        - If a higher level exists in config → advance level, keep under_review
        - If no higher level or super_admin → mark fully approved
        """
        config = await self._get_config(entity_type, approver_level + 1)

        if config and config.is_mandatory and approver_level != 99:
            # More approval levels required — advance
            await self._set_status(entity_type, entity, REVIEW_STATUS)
            await self._set_approval_level(entity_type, entity, approver_level + 1)
            message = (
                f"Approved at Level-{approver_level}. "
                f"Forwarded to Level-{approver_level + 1} approver."
            )
            await self._notify_next_approvers(entity_type, entity, approver_level + 1)
        else:
            # Final approval
            await self._set_status(entity_type, entity, APPROVED_STATUS)
            await self._set_decision_timestamp(entity_type, entity)
            message = "Application fully approved."
            await self._notify_applicant(entity_type, entity, "approved", comments)

            # Increment participant count for training programs
            if entity_type == "training_application":
                await self._increment_participant_count(entity.program_id)

        return {"status": "success", "message": message, "new_entity_status": entity.status}

    # ─────────────────────────────────────────────────────────

    async def _handle_reject(
        self,
        entity_type: EntityType,
        entity,
        approver: User,
        approver_level: int,
        comments: str,
    ) -> dict:
        await self._set_status(entity_type, entity, REJECTED_STATUS)
        await self._set_decision_timestamp(entity_type, entity)
        await self._notify_applicant(entity_type, entity, "rejected", comments)

        return {
            "status": "success",
            "message": "Application rejected.",
            "new_entity_status": REJECTED_STATUS,
        }

    # ─────────────────────────────────────────────────────────

    async def _handle_more_info(
        self,
        entity_type: EntityType,
        entity,
        approver: User,
        approver_level: int,
        comments: str,
    ) -> dict:
        await self._set_status(entity_type, entity, INFO_STATUS)
        await self._notify_applicant(entity_type, entity, "more_info_required", comments)

        return {
            "status": "success",
            "message": "More information requested from applicant.",
            "new_entity_status": INFO_STATUS,
        }

    # ─────────────────────────────────────────────────────────

    async def _handle_escalate(
        self,
        entity_type: EntityType,
        entity,
        approver: User,
        approver_level: int,
        comments: str,
    ) -> dict:
        next_level = approver_level + 1
        config = await self._get_config(entity_type, next_level)

        if not config:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"No Level-{next_level} approver configured for {entity_type}.",
            )

        await self._set_approval_level(entity_type, entity, next_level)
        await self._set_status(entity_type, entity, REVIEW_STATUS)
        await self._notify_next_approvers(entity_type, entity, next_level)

        return {
            "status": "success",
            "message": f"Escalated to Level-{next_level} approver.",
            "new_entity_status": REVIEW_STATUS,
        }

    # ─────────────────────────────────────────────────────────

    async def _handle_withdraw(
        self,
        entity_type: EntityType,
        entity,
        approver: User,
        comments: str,
    ) -> dict:
        # Only the applicant themselves or super_admin can withdraw
        applicant_user_id = await self._get_applicant_user_id(entity_type, entity)

        if approver.role != UserRole.SUPER_ADMIN and approver.id != applicant_user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the applicant or a super admin can withdraw an application.",
            )

        await self._set_status(entity_type, entity, "withdrawn")

        return {
            "status": "success",
            "message": "Application withdrawn.",
            "new_entity_status": "withdrawn",
        }

    # =========================================================
    # PRIVATE: entity helpers
    # =========================================================

    async def _load_entity(self, entity_type: EntityType, entity_id: int):
        if entity_type == "training_application":
            entity = await self.db.get(TrainingApplication, entity_id)
        elif entity_type == "research_participation":
            entity = await self.db.get(ResearchParticipant, entity_id)
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown entity_type '{entity_type}'.",
            )

        if not entity:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"{entity_type} #{entity_id} not found.",
            )
        return entity

    def _assert_actionable(self, entity, entity_type: EntityType):
        terminal_statuses = {"approved", "rejected", "withdrawn"}

        current = entity.status
        if isinstance(current, str):
            current_val = current
        else:
            current_val = current.value  # handle Enum

        if current_val in terminal_statuses:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"This {entity_type} is already in a terminal state ('{current_val}') "
                    "and cannot be actioned further."
                ),
            )

    async def _set_status(self, entity_type: EntityType, entity, new_status: str):
        entity.status = new_status
        entity.updated_at = datetime.utcnow()

    async def _set_approval_level(
        self, entity_type: EntityType, entity, new_level: int
    ):
        if entity_type == "training_application":
            entity.current_approval_level = new_level

    async def _set_decision_timestamp(self, entity_type: EntityType, entity):
        if entity_type == "training_application":
            entity.decision_at = datetime.utcnow()

    async def _get_applicant_user_id(
        self, entity_type: EntityType, entity
    ) -> Optional[int]:
        """Resolve the user_id of the person who submitted the application."""
        if entity_type == "training_application":
            stmt = select(User).where(User.employee_id == entity.employee_id)
        else:
            stmt = select(User).where(User.employee_id == entity.employee_id)

        result = await self.db.execute(stmt)
        user = result.scalar_one_or_none()
        return user.id if user else None

    async def _increment_participant_count(self, program_id: int):
        from app.models.training import TrainingProgram

        stmt = (
            update(TrainingProgram)
            .where(TrainingProgram.id == program_id)
            .values(
                current_participants=TrainingProgram.current_participants + 1
            )
        )
        await self.db.execute(stmt)

    # =========================================================
    # PRIVATE: workflow config helpers
    # =========================================================

    async def _get_config(
        self, entity_type: EntityType, level: int
    ) -> Optional[ApprovalWorkflowConfig]:
        stmt = select(ApprovalWorkflowConfig).where(
            and_(
                ApprovalWorkflowConfig.entity_type == entity_type,
                ApprovalWorkflowConfig.level == level,
            )
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    # =========================================================
    # PRIVATE: notification helpers
    # =========================================================

    async def _notify_applicant(
        self,
        entity_type: EntityType,
        entity,
        action: str,
        comments: str,
    ):
        user_id = await self._get_applicant_user_id(entity_type, entity)
        if not user_id:
            return

        notif_type_map = {
            "approved":           "application_approved",
            "rejected":           "application_rejected",
            "more_info_required": "more_info_required",
        }

        title_map = {
            "approved":           "Your application has been approved",
            "rejected":           "Your application has been rejected",
            "more_info_required": "Additional information required",
        }

        notif = Notification(
            user_id=user_id,
            type=notif_type_map.get(action, "application_approved"),
            title=title_map.get(action, "Application update"),
            message=comments or title_map.get(action, ""),
            entity_type=entity_type,
            entity_id=entity.id,
        )
        self.db.add(notif)

    async def _notify_next_approvers(
        self,
        entity_type: EntityType,
        entity,
        next_level: int,
    ):
        config = await self._get_config(entity_type, next_level)
        if not config:
            return

        # Find all users with the required role
        stmt = select(User).where(
            and_(
                User.role == config.role_required,
                User.is_active == True,
            )
        )
        approvers = (await self.db.execute(stmt)).scalars().all()

        for approver in approvers:
            notif = Notification(
                user_id=approver.id,
                type="approval_required",
                title="New item pending your approval",
                message=(
                    f"A {entity_type.replace('_', ' ')} requires your "
                    f"Level-{next_level} approval."
                ),
                entity_type=entity_type,
                entity_id=entity.id,
            )
            self.db.add(notif)

    # =========================================================
    # PRIVATE: queue serializer
    # =========================================================

    async def _serialize_queue_item(
        self,
        entity_type: EntityType,
        entity,
        approver_level: int,
    ) -> dict:
        base = {
            "entity_type": entity_type,
            "entity_id": entity.id,
            "status": entity.status
            if isinstance(entity.status, str)
            else entity.status.value,
        }

        if entity_type == "training_application":
            # Load related employee and program names lazily
            from app.models.employee import Employee
            from app.models.training import TrainingProgram

            employee = await self.db.get(Employee, entity.employee_id)
            program = await self.db.get(TrainingProgram, entity.program_id)

            base.update(
                {
                    "applied_at": entity.applied_at.isoformat(),
                    "current_approval_level": entity.current_approval_level,
                    "employee_name": employee.full_name if employee else None,
                    "employee_id": employee.employee_id if employee else None,
                    "program_title": program.title if program else None,
                    "program_type": program.type if program else None,
                    "program_start_date": program.start_date.isoformat()
                    if program
                    else None,
                }
            )

        elif entity_type == "research_participation":
            from app.models.employee import Employee
            from app.models.research import ResearchInitiative

            employee = await self.db.get(Employee, entity.employee_id)
            research = await self.db.get(ResearchInitiative, entity.research_id)

            base.update(
                {
                    "joined_at": entity.joined_at.isoformat(),
                    "participant_role": entity.role,
                    "employee_name": employee.full_name if employee else None,
                    "employee_id": employee.employee_id if employee else None,
                    "research_title": research.title if research else None,
                    "research_status": research.status if research else None,
                }
            )

        return base