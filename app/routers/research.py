# app/routers/research.py

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User, UserRole
from app.models.research import ResearchInitiative, ResearchParticipant, ResearchDocument
from app.utils.pagination import paginate

router = APIRouter(prefix="/research", tags=["Research"])

COORDINATOR_ROLES = [UserRole.SUPER_ADMIN, UserRole.RESEARCH_COORDINATOR]


# ── Research Initiatives ─────────────────────────────────────

@router.get("/")
async def list_initiatives(
    status:      Optional[str] = Query(None),
    category_id: Optional[int] = Query(None),
    page:        int = Query(1, ge=1),
    per_page:    int = Query(25, ge=1, le=100),
    db:          AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(ResearchInitiative).options(
        selectinload(ResearchInitiative.category),
        selectinload(ResearchInitiative.lead_researcher),
        selectinload(ResearchInitiative.participants),
    )
    filters = []
    if status:      filters.append(ResearchInitiative.status == status)
    if category_id: filters.append(ResearchInitiative.category_id == category_id)
    if filters:
        stmt = stmt.where(and_(*filters))
    stmt = stmt.order_by(ResearchInitiative.created_at.desc())
    return await paginate(db, stmt, page, per_page)


@router.get("/{research_id}")
async def get_initiative(
    research_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    research = await db.get(ResearchInitiative, research_id)
    if not research:
        raise HTTPException(status_code=404, detail="Research initiative not found")
    return research


@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_initiative(
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role not in COORDINATOR_ROLES:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    payload["created_by"] = current_user.id
    research = ResearchInitiative(**payload)
    db.add(research)
    await db.flush()
    return research


@router.put("/{research_id}")
async def update_initiative(
    research_id: int,
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role not in COORDINATOR_ROLES:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    research = await db.get(ResearchInitiative, research_id)
    if not research:
        raise HTTPException(status_code=404, detail="Research initiative not found")
    for key, value in payload.items():
        if hasattr(research, key):
            setattr(research, key, value)
    await db.flush()
    return research


@router.delete("/{research_id}", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_initiative(
    research_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role not in COORDINATOR_ROLES:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    research = await db.get(ResearchInitiative, research_id)
    if not research:
        raise HTTPException(status_code=404, detail="Research initiative not found")
    research.status = "cancelled"
    await db.flush()


# ── Participants ─────────────────────────────────────────────

@router.get("/{research_id}/participants")
async def list_participants(
    research_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = (
        select(ResearchParticipant)
        .where(ResearchParticipant.research_id == research_id)
        .options(selectinload(ResearchParticipant.employee))
    )
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("/{research_id}/participants", status_code=status.HTTP_201_CREATED)
async def apply_to_research(
    research_id: int,
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Employees apply themselves; coordinators can add directly
    if current_user.role == UserRole.EMPLOYEE:
        employee_id = current_user.employee_id
    else:
        employee_id = payload.get("employee_id")
        if not employee_id:
            raise HTTPException(status_code=422, detail="employee_id is required")

    # Check research exists
    research = await db.get(ResearchInitiative, research_id)
    if not research:
        raise HTTPException(status_code=404, detail="Research initiative not found")

    # Prevent duplicates
    existing = await db.execute(
        select(ResearchParticipant).where(
            and_(
                ResearchParticipant.research_id == research_id,
                ResearchParticipant.employee_id == employee_id,
            )
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Already a participant in this research")

    participant = ResearchParticipant(
        research_id=research_id,
        employee_id=employee_id,
        role=payload.get("role", "contributor"),
    )
    db.add(participant)
    await db.flush()
    return participant


@router.delete("/{research_id}/participants/{participant_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_participant(
    research_id:    int,
    participant_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    participant = await db.get(ResearchParticipant, participant_id)
    if not participant or participant.research_id != research_id:
        raise HTTPException(status_code=404, detail="Participant not found")

    if current_user.role == UserRole.EMPLOYEE:
        if current_user.employee_id != participant.employee_id:
            raise HTTPException(status_code=403, detail="Access denied")

    participant.status = "withdrawn"
    await db.flush()


# ── Documents ────────────────────────────────────────────────

@router.get("/{research_id}/documents")
async def list_documents(
    research_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(ResearchDocument).where(ResearchDocument.research_id == research_id)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("/{research_id}/documents", status_code=status.HTTP_201_CREATED)
async def upload_document(
    research_id: int,
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    research = await db.get(ResearchInitiative, research_id)
    if not research:
        raise HTTPException(status_code=404, detail="Research initiative not found")

    doc = ResearchDocument(
        research_id=research_id,
        uploaded_by=current_user.id,
        **payload,
    )
    db.add(doc)
    await db.flush()
    return doc


@router.delete("/{research_id}/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    research_id: int,
    document_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    doc = await db.get(ResearchDocument, document_id)
    if not doc or doc.research_id != research_id:
        raise HTTPException(status_code=404, detail="Document not found")
    if current_user.role not in COORDINATOR_ROLES and doc.uploaded_by != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")
    await db.delete(doc)
    await db.flush()