# app/models/master_data.py

from sqlalchemy import Column, Integer, SmallInteger, String, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class Division(Base):
    __tablename__ = "divisions"
    id         = Column(Integer, primary_key=True, autoincrement=True)
    name       = Column(String(255), nullable=False)
    code       = Column(String(50), nullable=False, unique=True)
    is_active  = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    districts  = relationship("District", back_populates="division")


class District(Base):
    __tablename__ = "districts"
    id          = Column(Integer, primary_key=True, autoincrement=True)
    division_id = Column(Integer, ForeignKey("divisions.id"), nullable=False)
    name        = Column(String(255), nullable=False)
    code        = Column(String(50), nullable=False, unique=True)
    is_active   = Column(Integer, nullable=False, default=1)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())
    division    = relationship("Division", back_populates="districts")


class Ministry(Base):
    __tablename__ = "ministries"
    id          = Column(Integer, primary_key=True, autoincrement=True)
    name        = Column(String(255), nullable=False, unique=True)
    code        = Column(String(50), nullable=False, unique=True)
    is_active   = Column(Integer, nullable=False, default=1)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())
    departments = relationship("Department", back_populates="ministry")


class Department(Base):
    __tablename__ = "departments"
    id          = Column(Integer, primary_key=True, autoincrement=True)
    ministry_id = Column(Integer, ForeignKey("ministries.id"), nullable=False)
    name        = Column(String(255), nullable=False)
    code        = Column(String(50), nullable=False)
    is_active   = Column(Integer, nullable=False, default=1)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())
    ministry    = relationship("Ministry", back_populates="departments")


class Designation(Base):
    __tablename__ = "designations"
    id          = Column(Integer, primary_key=True, autoincrement=True)
    name        = Column(String(255), nullable=False, unique=True)
    grade_level = Column(SmallInteger)
    is_active   = Column(Integer, nullable=False, default=1)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())


class TrainingCategory(Base):
    __tablename__ = "training_categories"
    id          = Column(Integer, primary_key=True, autoincrement=True)
    name        = Column(String(255), nullable=False)
    code        = Column(String(50), nullable=False, unique=True)
    description = Column(String(500))
    is_active   = Column(Integer, nullable=False, default=1)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())