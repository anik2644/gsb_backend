from sqlalchemy import Column, Integer, String, Date, Text, Enum, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum
from app.database import Base

class Gender(str, enum.Enum):
    MALE = "male"
    FEMALE = "female"
    OTHER = "other"

class ServiceType(str, enum.Enum):
    PERMANENT = "permanent"
    CONTRACT = "contract"
    DEPUTATION = "deputation"

class EmployeeStatus(str, enum.Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"

class Employee(Base):
    __tablename__ = "employees"

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(String(50), unique=True, nullable=False, index=True)
    full_name = Column(String(255), nullable=False)
    father_name = Column(String(255))
    mother_name = Column(String(255))
    date_of_birth = Column(Date, nullable=False)
    gender = Column(Enum(Gender), nullable=False)
    photo_path = Column(String(500))

    present_address = Column(Text, nullable=False)
    permanent_address = Column(Text, nullable=False)
    district_id = Column(Integer, ForeignKey("districts.id"))
    division_id = Column(Integer, ForeignKey("divisions.id"))

    current_position = Column(String(255), nullable=False)
    designation_id = Column(Integer, ForeignKey("designations.id"), nullable=False)
    ministry_id = Column(Integer, ForeignKey("ministries.id"), nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)
    office_name = Column(String(255), nullable=False)
    joining_date = Column(Date, nullable=False)
    service_type = Column(Enum(ServiceType), nullable=False)

    office_phone = Column(String(20))
    personal_mobile = Column(String(20), nullable=False)
    emergency_contact = Column(String(20), nullable=False)
    email = Column(String(255), nullable=False)
    nid_number = Column(String(20), unique=True, nullable=False)
    passport_number = Column(String(50))
    status = Column(Enum(EmployeeStatus), default=EmployeeStatus.ACTIVE)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    user = relationship("User", back_populates="employee", foreign_keys="User.employee_id")
    training_applications = relationship("TrainingApplication", back_populates="employee")
    training_history = relationship("TrainingHistory", back_populates="employee")
    research_participations = relationship("ResearchParticipant", back_populates="employee")
    designation = relationship("Designation")
    ministry = relationship("Ministry")
    department = relationship("Department")