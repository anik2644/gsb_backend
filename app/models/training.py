from sqlalchemy import Column, Integer, String, Date, Text, Enum, ForeignKey, DateTime, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum
from app.database import Base

class TrainingType(str, enum.Enum):
    DOMESTIC = "domestic"
    FOREIGN = "foreign"

class ApplicationStatus(str, enum.Enum):
    PENDING = "pending"
    UNDER_REVIEW = "under_review"
    MORE_INFO_REQUIRED = "more_info_required"
    APPROVED = "approved"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"

class TrainingProgram(Base):
    __tablename__ = "training_programs"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(500), nullable=False)
    type = Column(Enum(TrainingType), nullable=False)
    category_id = Column(Integer, ForeignKey("training_categories.id"))
    provider = Column(String(255), nullable=False)
    country = Column(String(100))
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    max_participants = Column(Integer, nullable=False)
    eligibility_criteria = Column(Text)
    description = Column(Text)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    status = Column(String(50), default="active")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    applications = relationship("TrainingApplication", back_populates="program")
    category = relationship("TrainingCategory")

class TrainingApplication(Base):
    __tablename__ = "training_applications"

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=False)
    program_id = Column(Integer, ForeignKey("training_programs.id"), nullable=False)
    status = Column(Enum(ApplicationStatus), default=ApplicationStatus.PENDING)
    motivation = Column(Text)
    current_approval_level = Column(Integer, default=1)
    applied_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    employee = relationship("Employee", back_populates="training_applications")
    program = relationship("TrainingProgram", back_populates="applications")
    approvals = relationship("ApprovalWorkflow",
                             primaryjoin="and_(ApprovalWorkflow.entity_type=='training_application', "
                                        "ApprovalWorkflow.entity_id==TrainingApplication.id)",
                             foreign_keys="[ApprovalWorkflow.entity_id]",
                             overlaps="approvals")

class TrainingHistory(Base):
    __tablename__ = "training_history"

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=False)
    program_id = Column(Integer, ForeignKey("training_programs.id"), nullable=True)
    training_type = Column(Enum(TrainingType), nullable=False)
    year = Column(Integer, nullable=False)
    provider = Column(String(255), nullable=False)
    duration = Column(String(100))
    is_completed = Column(Boolean, default=False)
    has_certificate = Column(Boolean, default=False)
    certificate_path = Column(String(500))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    employee = relationship("Employee", back_populates="training_history")


class TrainingCategory:
    pass