# app/models/audit.py

from sqlalchemy import Column, BigInteger, Integer, String, Text, JSON, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id          = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id     = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action      = Column(String(100), nullable=False)
    entity_type = Column(String(100), nullable=False)
    entity_id   = Column(Integer)
    old_values  = Column(JSON)
    new_values  = Column(JSON)
    ip_address  = Column(String(45))
    user_agent  = Column(String(500))
    description = Column(Text)
    created_at  = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    user = relationship("User", foreign_keys=[user_id])