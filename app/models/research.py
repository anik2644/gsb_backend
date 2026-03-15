# app/models/research.py
# ============================================================
# EduAdmin - Research Models
# Tables:
#   - research_initiatives
#   - research_participants
#   - research_documents
# ============================================================

from sqlalchemy import (
    Column, Integer, SmallInteger, String, Text, Date,
    Enum, DateTime, ForeignKey, DECIMAL
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum

from app.database import Base


# ============================================================
# ENUMS
# ============================================================

class ResearchStatus(str, enum.Enum):
    PROPOSED    = "proposed"
    UNDER_REVIEW = "under_review"
    APPROVED    = "approved"
    ONGOING     = "ongoing"
    COMPLETED   = "completed"
    PUBLISHED   = "published"
    CANCELLED   = "cancelled"


class ParticipantRole(str, enum.Enum):
    LEAD         = "lead"
    CO_RESEARCHER = "co_researcher"
    CONTRIBUTOR  = "contributor"
    REVIEWER     = "reviewer"


class ParticipantStatus(str, enum.Enum):
    PENDING   = "pending"
    APPROVED  = "approved"
    REJECTED  = "rejected"
    WITHDRAWN = "withdrawn"


class DocumentType(str, enum.Enum):
    PROPOSAL        = "proposal"
    PROGRESS_REPORT = "progress_report"
    FINAL_REPORT    = "final_report"
    PUBLICATION     = "publication"
    OTHER           = "other"


# ============================================================
# RESEARCH INITIATIVE
# ============================================================

class ResearchInitiative(Base):
    __tablename__ = "research_initiatives"

    id                  = Column(Integer, primary_key=True, autoincrement=True)
    title               = Column(String(500), nullable=False)
    category_id         = Column(Integer, ForeignKey("research_categories.id"), nullable=False)
    lead_researcher_id  = Column(Integer, ForeignKey("employees.id"), nullable=False)
    institution         = Column(String(255))
    start_date          = Column(Date, nullable=False)
    expected_completion = Column(Date)
    actual_completion   = Column(Date)
    status              = Column(
                            Enum(ResearchStatus),
                            nullable=False,
                            default=ResearchStatus.PROPOSED
                          )
    abstract            = Column(Text)
    keywords            = Column(String(500), comment="Comma-separated keywords")
    publication_url     = Column(String(1000))
    budget_allocated    = Column(DECIMAL(15, 2))
    created_by          = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at          = Column(DateTime(timezone=True), server_default=func.now())
    updated_at          = Column(DateTime(timezone=True), onupdate=func.now())

    # ── Relationships ────────────────────────────────────────
    category        = relationship("ResearchCategory",  foreign_keys=[category_id])
    lead_researcher = relationship("Employee",          foreign_keys=[lead_researcher_id])
    created_by_user = relationship("User",              foreign_keys=[created_by])
    participants    = relationship(
                        "ResearchParticipant",
                        back_populates="research",
                        cascade="all, delete-orphan"
                      )
    documents       = relationship(
                        "ResearchDocument",
                        back_populates="research",
                        cascade="all, delete-orphan"
                      )

    def __repr__(self):
        return f"<ResearchInitiative id={self.id} title={self.title!r} status={self.status}>"


# ============================================================
# RESEARCH PARTICIPANT
# ============================================================

class ResearchParticipant(Base):
    __tablename__ = "research_participants"

    id          = Column(Integer, primary_key=True, autoincrement=True)
    research_id = Column(Integer, ForeignKey("research_initiatives.id", ondelete="CASCADE"), nullable=False)
    employee_id = Column(Integer, ForeignKey("employees.id"), nullable=False)
    role        = Column(
                    Enum(ParticipantRole),
                    nullable=False,
                    default=ParticipantRole.CONTRIBUTOR
                  )
    status      = Column(
                    Enum(ParticipantStatus),
                    nullable=False,
                    default=ParticipantStatus.PENDING
                  )
    joined_at   = Column(DateTime(timezone=True), server_default=func.now())
    updated_at  = Column(DateTime(timezone=True), onupdate=func.now())

    # ── Relationships ────────────────────────────────────────
    research = relationship("ResearchInitiative", back_populates="participants")
    employee = relationship("Employee", foreign_keys=[employee_id])

    def __repr__(self):
        return (
            f"<ResearchParticipant id={self.id} "
            f"research_id={self.research_id} "
            f"employee_id={self.employee_id} "
            f"role={self.role} status={self.status}>"
        )


# ============================================================
# RESEARCH DOCUMENT
# ============================================================

class ResearchDocument(Base):
    __tablename__ = "research_documents"

    id            = Column(Integer, primary_key=True, autoincrement=True)
    research_id   = Column(Integer, ForeignKey("research_initiatives.id", ondelete="CASCADE"), nullable=False)
    document_type = Column(Enum(DocumentType), nullable=False)
    file_name     = Column(String(255), nullable=False)
    file_path     = Column(String(500), nullable=False)
    file_size     = Column(Integer, comment="Size in bytes")
    mime_type     = Column(String(100))
    uploaded_by   = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at    = Column(DateTime(timezone=True), server_default=func.now())

    # ── Relationships ────────────────────────────────────────
    research         = relationship("ResearchInitiative", back_populates="documents")
    uploaded_by_user = relationship("User", foreign_keys=[uploaded_by])

    def __repr__(self):
        return (
            f"<ResearchDocument id={self.id} "
            f"research_id={self.research_id} "
            f"type={self.document_type} "
            f"file={self.file_name!r}>"
        )


# ============================================================
# RESEARCH CATEGORY  (master data — referenced by initiative)
# ============================================================

class ResearchCategory(Base):
    __tablename__ = "research_categories"

    id          = Column(Integer, primary_key=True, autoincrement=True)
    name        = Column(String(255), nullable=False)
    code        = Column(String(50),  nullable=False, unique=True)
    description = Column(Text)
    is_active   = Column(Integer, nullable=False, default=1)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())

    initiatives = relationship("ResearchInitiative", back_populates="category")

    def __repr__(self):
        return f"<ResearchCategory id={self.id} code={self.code!r}>"