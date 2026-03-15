from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User, UserRole
from app.services.approval_service import ApprovalService

router = APIRouter(prefix="/approvals", tags=["approvals"])

@router.get("/queue")
async def get_approval_queue(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Returns pending items for the current approver's level."""
    if current_user.role not in [UserRole.APPROVER_L1, UserRole.APPROVER_L2, UserRole.SUPER_ADMIN]:
        raise HTTPException(status_code=403, detail="Not an approver")
    service = ApprovalService(db)
    return await service.get_queue(current_user)

@router.post("/{entity_type}/{entity_id}/action")
async def take_action(
    entity_type: str,   # "training_application" | "research_participant"
    entity_id: int,
    action: str,        # "approve" | "reject" | "request_info" | "escalate"
    comments: str = "",
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    service = ApprovalService(db)
    return await service.process_action(
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        comments=comments,
        approver=current_user
    )

@router.get("/{entity_type}/{entity_id}/history")
async def get_approval_history(
    entity_type: str,
    entity_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    service = ApprovalService(db)
    return await service.get_history(entity_type, entity_id)