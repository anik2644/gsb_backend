# app/routers/training.py

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User, UserRole
from app.models.training import TrainingProgram, TrainingApplication, TrainingHistory, ApplicationStatus
from app.utils.pagination import paginate

router = APIRouter(prefix="/training", tags=["Training"])

COORDINATOR_ROLES = [UserRole.SUPER_ADMIN, UserRole.HR_ADMIN, UserRole.TRAINING_COORDINATOR]


# ── Training Programs ────────────────────────────────────────

@router.get("/programs")
async def list_programs(
    type:        Optional[str] = Query(None, description="domestic | foreign"),
    category_id: Optional[int] = Query(None),
    status:      Optional[str] = Query(None),
    page:        int = Query(1, ge=1),
    per_page:    int = Query(25, ge=1, le=100),
    db:          AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(TrainingProgram).options(selectinload(TrainingProgram.category))
    filters = []
    if type:        filters.append(TrainingProgram.type == type)
    if category_id: filters.append(TrainingProgram.category_id == category_id)
    if status:      filters.append(TrainingProgram.status == status)
    if filters:
        stmt = stmt.where(and_(*filters))
    stmt = stmt.order_by(TrainingProgram.start_date.desc())
    return await paginate(db, stmt, page, per_page)


@router.get("/programs/{program_id}")
async def get_program(
    program_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    prog = await db.get(TrainingProgram, program_id)
    if not prog:
        raise HTTPException(status_code=404, detail="Training program not found")
    return prog


@router.post("/programs", status_code=status.HTTP_201_CREATED)
async def create_program(
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role not in COORDINATOR_ROLES:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    payload["created_by"] = current_user.id
    prog = TrainingProgram(**payload)
    db.add(prog)
    await db.flush()
    return prog


@router.put("/programs/{program_id}")
async def update_program(
    program_id: int,
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role not in COORDINATOR_ROLES:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    prog = await db.get(TrainingProgram, program_id)
    if not prog:
        raise HTTPException(status_code=404, detail="Training program not found")
    for key, value in payload.items():
        if hasattr(prog, key):
            setattr(prog, key, value)
    await db.flush()
    return prog


@router.delete("/programs/{program_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_program(
    program_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role not in [UserRole.SUPER_ADMIN, UserRole.TRAINING_COORDINATOR]:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    prog = await db.get(TrainingProgram, program_id)
    if not prog:
        raise HTTPException(status_code=404, detail="Training program not found")
    prog.status = "cancelled"
    await db.flush()


# ── Training Applications ────────────────────────────────────

@router.get("/applications")
async def list_applications(
    employee_id: Optional[int] = Query(None),
    program_id:  Optional[int] = Query(None),
    status:      Optional[str] = Query(None),
    page:        int = Query(1, ge=1),
    per_page:    int = Query(25, ge=1, le=100),
    db:          AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(TrainingApplication)
    filters = []

    # Employees only see their own
    if current_user.role == UserRole.EMPLOYEE:
        filters.append(TrainingApplication.employee_id == current_user.employee_id)
    elif employee_id:
        filters.append(TrainingApplication.employee_id == employee_id)

    if program_id: filters.append(TrainingApplication.program_id == program_id)
    if status:     filters.append(TrainingApplication.status == status)
    if filters:
        stmt = stmt.where(and_(*filters))

    return await paginate(db, stmt, page, per_page)


@router.get("/applications/{application_id}")
async def get_application(
    application_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    app = await db.get(TrainingApplication, application_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    if current_user.role == UserRole.EMPLOYEE and current_user.employee_id != app.employee_id:
        raise HTTPException(status_code=403, detail="Access denied")

    return app


@router.post("/applications", status_code=status.HTTP_201_CREATED)
async def apply_for_training(
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Employees apply for themselves; coordinators can nominate
    if current_user.role == UserRole.EMPLOYEE:
        payload["employee_id"] = current_user.employee_id

    if not payload.get("employee_id"):
        raise HTTPException(status_code=422, detail="employee_id is required")

    # Check for duplicate application
    existing = await db.execute(
        select(TrainingApplication).where(
            and_(
                TrainingApplication.employee_id == payload["employee_id"],
                TrainingApplication.program_id  == payload["program_id"],
            )
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Already applied for this program")

    # Check seats available
    prog = await db.get(TrainingProgram, payload["program_id"])
    if not prog:
        raise HTTPException(status_code=404, detail="Training program not found")
    if prog.current_participants >= prog.max_participants:
        raise HTTPException(status_code=409, detail="No seats available")

    application = TrainingApplication(**payload)
    db.add(application)
    await db.flush()
    return application


@router.delete("/applications/{application_id}", status_code=status.HTTP_204_NO_CONTENT)
async def withdraw_application(
    application_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    app = await db.get(TrainingApplication, application_id)
    if not app:
        raise HTTPException(status_code=404, detail="Application not found")

    if current_user.role == UserRole.EMPLOYEE and current_user.employee_id != app.employee_id:
        raise HTTPException(status_code=403, detail="Access denied")

    if app.status in (ApplicationStatus.APPROVED, ApplicationStatus.REJECTED):
        raise HTTPException(status_code=409, detail=f"Cannot withdraw a {app.status} application")

    app.status = ApplicationStatus.WITHDRAWN
    await db.flush()


# ── Training History ─────────────────────────────────────────

@router.get("/history")
async def list_history(
    employee_id: Optional[int] = Query(None),
    year:        Optional[int] = Query(None),
    page:        int = Query(1, ge=1),
    per_page:    int = Query(25, ge=1, le=100),
    db:          AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(TrainingHistory)
    filters = []
    if current_user.role == UserRole.EMPLOYEE:
        filters.append(TrainingHistory.employee_id == current_user.employee_id)
    elif employee_id:
        filters.append(TrainingHistory.employee_id == employee_id)
    if year:
        filters.append(TrainingHistory.year == year)
    if filters:
        stmt = stmt.where(and_(*filters))
    return await paginate(db, stmt, page, per_page)


@router.post("/history", status_code=status.HTTP_201_CREATED)
async def add_history(
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role not in COORDINATOR_ROLES:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    payload["created_by"] = current_user.id
    record = TrainingHistory(**payload)
    db.add(record)
    await db.flush()
    return record