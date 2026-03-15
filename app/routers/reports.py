# app/routers/reports.py

from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_

from app.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User, UserRole
from app.models.employee import Employee
from app.models.training import TrainingApplication, TrainingHistory, TrainingProgram, ApplicationStatus
from app.models.research import ResearchInitiative, ResearchParticipant

router = APIRouter(prefix="/reports", tags=["Reports"])

REPORT_ROLES = [UserRole.SUPER_ADMIN, UserRole.HR_ADMIN, UserRole.AUDITOR,
                UserRole.TRAINING_COORDINATOR, UserRole.RESEARCH_COORDINATOR]


@router.get("/training-completion")
async def training_completion_report(
    year:       Optional[int] = Query(None),
    ministry_id: Optional[int] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = (
        select(
            Employee.full_name,
            Employee.employee_id,
            func.count(TrainingHistory.id).label("total_trainings"),
            func.sum(
                func.IF(TrainingHistory.is_completed == 1, 1, 0)
            ).label("completed"),
        )
        .join(TrainingHistory, TrainingHistory.employee_id == Employee.id, isouter=True)
        .group_by(Employee.id)
    )
    if year:
        stmt = stmt.where(TrainingHistory.year == year)
    if ministry_id:
        stmt = stmt.where(Employee.ministry_id == ministry_id)

    result = await db.execute(stmt)
    rows = result.all()
    return [
        {
            "employee_name":    r.full_name,
            "employee_id":      r.employee_id,
            "total_trainings":  r.total_trainings or 0,
            "completed":        r.completed or 0,
            "completion_rate":  round((r.completed or 0) / r.total_trainings * 100, 1)
                                if r.total_trainings else 0,
        }
        for r in rows
    ]


@router.get("/department-stats")
async def department_stats(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from app.models.master_data import Department
    stmt = (
        select(
            Department.name.label("department"),
            func.count(Employee.id).label("total_employees"),
            func.count(
                func.IF(Employee.status == "active", Employee.id, None)
            ).label("active_employees"),
        )
        .join(Employee, Employee.department_id == Department.id, isouter=True)
        .group_by(Department.id)
    )
    result = await db.execute(stmt)
    return [dict(r._mapping) for r in result.all()]


@router.get("/pending-approvals")
async def pending_approvals_report(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ta_count = await db.execute(
        select(func.count(TrainingApplication.id))
        .where(TrainingApplication.status.in_(["pending", "under_review"]))
    )
    rp_count = await db.execute(
        select(func.count(ResearchParticipant.id))
        .where(ResearchParticipant.status == "pending")
    )
    return {
        "pending_training_applications": ta_count.scalar(),
        "pending_research_participations": rp_count.scalar(),
    }


@router.get("/research-summary")
async def research_summary(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = (
        select(
            ResearchInitiative.status,
            func.count(ResearchInitiative.id).label("count"),
        )
        .group_by(ResearchInitiative.status)
    )
    result = await db.execute(stmt)
    return [dict(r._mapping) for r in result.all()]


@router.get("/dashboard-summary")
async def dashboard_summary(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    total_employees = (await db.execute(select(func.count(Employee.id)))).scalar()
    active_programs = (await db.execute(
        select(func.count(TrainingProgram.id)).where(TrainingProgram.status == "active")
    )).scalar()
    pending_approvals = (await db.execute(
        select(func.count(TrainingApplication.id))
        .where(TrainingApplication.status.in_(["pending", "under_review"]))
    )).scalar()
    active_research = (await db.execute(
        select(func.count(ResearchInitiative.id))
        .where(ResearchInitiative.status == "ongoing")
    )).scalar()

    return {
        "total_employees":    total_employees,
        "active_programs":    active_programs,
        "pending_approvals":  pending_approvals,
        "active_research":    active_research,
    }