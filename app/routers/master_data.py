# app/routers/master_data.py

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User, UserRole
from app.models.master_data import Ministry, Department, Designation, Division, District
from app.models.training import TrainingCategory
from app.models.research import ResearchCategory

router = APIRouter(prefix="/master", tags=["Master Data"])


def _require_admin(current_user: User):
    if current_user.role not in [UserRole.SUPER_ADMIN, UserRole.HR_ADMIN]:
        raise HTTPException(status_code=403, detail="Admin access required")


# ── Generic helpers ──────────────────────────────────────────
async def _list(db, model):
    result = await db.execute(select(model).where(model.is_active == 1))
    return result.scalars().all()


# ── Divisions ────────────────────────────────────────────────
@router.get("/divisions")
async def list_divisions(db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    return await _list(db, Division)


# ── Districts ────────────────────────────────────────────────
@router.get("/districts")
async def list_districts(db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    return await _list(db, District)


# ── Ministries ───────────────────────────────────────────────
@router.get("/ministries")
async def list_ministries(db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    return await _list(db, Ministry)


@router.post("/ministries", status_code=status.HTTP_201_CREATED)
async def create_ministry(payload: dict, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    _require_admin(current_user)
    obj = Ministry(**payload)
    db.add(obj)
    await db.flush()
    return obj


# ── Departments ──────────────────────────────────────────────
@router.get("/departments")
async def list_departments(
    ministry_id: int = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(Department).where(Department.is_active == 1)
    if ministry_id:
        stmt = stmt.where(Department.ministry_id == ministry_id)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("/departments", status_code=status.HTTP_201_CREATED)
async def create_department(payload: dict, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    _require_admin(current_user)
    obj = Department(**payload)
    db.add(obj)
    await db.flush()
    return obj


# ── Designations ─────────────────────────────────────────────
@router.get("/designations")
async def list_designations(db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    return await _list(db, Designation)


@router.post("/designations", status_code=status.HTTP_201_CREATED)
async def create_designation(payload: dict, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    _require_admin(current_user)
    obj = Designation(**payload)
    db.add(obj)
    await db.flush()
    return obj


# ── Training Categories ──────────────────────────────────────
@router.get("/training-categories")
async def list_training_categories(db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    return await _list(db, TrainingCategory)


# ── Research Categories ──────────────────────────────────────
@router.get("/research-categories")
async def list_research_categories(db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_user)):
    return await _list(db, ResearchCategory)