# app/models/approval.py

from sqlalchemy import Column, Integer, SmallInteger, String, Text, Enum, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum
from app.database import Base


class ApprovalEntityType(str, enum.Enum):
    TRAINING_APPLICATION   = "training_application"
    RESEARCH_PARTICIPATION = "research_participation"


class ApprovalAction(str, enum.Enum):
    SUBMITTED            = "submitted"
    APPROVED             = "approved"
    REJECTED             = "rejected"
    MORE_INFO_REQUESTED  = "more_info_requested"
    ESCALATED            = "escalated"
    WITHDRAWN            = "withdrawn"


class ApprovalRoleRequired(str, enum.Enum):
    APPROVER_L1  = "approver_l1"
    APPROVER_L2  = "approver_l2"
    SUPER_ADMIN  = "super_admin"


class ApprovalWorkflow(Base):
    """
    Immutable audit trail of every approval action taken.
    One row per action — never updated, only inserted.
    """
    __tablename__ = "approval_workflows"

    id             = Column(Integer, primary_key=True, autoincrement=True)
    entity_type    = Column(Enum(ApprovalEntityType), nullable=False, index=True)
    entity_id      = Column(Integer, nullable=False, index=True)
    approver_id    = Column(Integer, ForeignKey("users.id"), nullable=False)
    approval_level = Column(SmallInteger, nullable=False)
    action         = Column(Enum(ApprovalAction), nullable=False)
    comments       = Column(Text)
    actioned_at    = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    approver = relationship("User", foreign_keys=[approver_id])


class ApprovalWorkflowConfig(Base):
    """
    Configures how many levels of approval each entity type requires
    and which role handles each level.
    """
    __tablename__ = "approval_workflow_configs"

    id               = Column(Integer, primary_key=True, autoincrement=True)
    entity_type      = Column(Enum(ApprovalEntityType), nullable=False)
    level            = Column(SmallInteger, nullable=False)
    role_required    = Column(Enum(ApprovalRoleRequired), nullable=False)
    is_mandatory     = Column(Integer, nullable=False, default=1)
    escalation_days  = Column(SmallInteger, nullable=False, default=3)
    created_at       = Column(DateTime(timezone=True), server_default=func.now())