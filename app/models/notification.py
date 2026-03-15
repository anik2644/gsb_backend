# app/models/notification.py

from sqlalchemy import Column, Integer, String, Text, Enum, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum
from app.database import Base


class NotificationType(str, enum.Enum):
    APPLICATION_SUBMITTED    = "application_submitted"
    APPROVAL_REQUIRED        = "approval_required"
    APPLICATION_APPROVED     = "application_approved"
    APPLICATION_REJECTED     = "application_rejected"
    MORE_INFO_REQUIRED       = "more_info_required"
    TRAINING_REMINDER        = "training_reminder"
    DOCUMENT_UPLOAD_REQUIRED = "document_upload_required"
    SYSTEM_ANNOUNCEMENT      = "system_announcement"


class Notification(Base):
    __tablename__ = "notifications"

    id          = Column(Integer, primary_key=True, autoincrement=True)
    user_id     = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    type        = Column(Enum(NotificationType), nullable=False)
    title       = Column(String(255), nullable=False)
    message     = Column(Text, nullable=False)
    entity_type = Column(String(100))
    entity_id   = Column(Integer)
    is_read     = Column(Integer, nullable=False, default=0)
    read_at     = Column(DateTime(timezone=True))
    created_at  = Column(DateTime(timezone=True), server_default=func.now())

    user = relationship("User", foreign_keys=[user_id])