# app/routers/employees.py

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.core.dependencies import get_current_user
from app.models.user import User, UserRole
from app.models.employee import Employee, EmployeeStatus
from app.utils.pagination import paginate

router = APIRouter(prefix="/employees", tags=["Employees"])

WRITE_ROLES = [UserRole.SUPER_ADMIN, UserRole.HR_ADMIN]


# ── List / Search ────────────────────────────────────────────
@router.get("/")
async def list_employees(
    search:      Optional[str] = Query(None, description="Search by name or employee_id"),
    ministry_id: Optional[int] = Query(None),
    dept_id:     Optional[int] = Query(None),
    status:      Optional[str] = Query(None),
    page:        int = Query(1, ge=1),
    per_page:    int = Query(25, ge=1, le=100),
    db:          AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(Employee).options(
        selectinload(Employee.designation),
        selectinload(Employee.ministry),
        selectinload(Employee.department),
    )

    filters = []
    if search:
        filters.append(
            Employee.full_name.ilike(f"%{search}%") |
            Employee.employee_id.ilike(f"%{search}%")
        )
    if ministry_id:
        filters.append(Employee.ministry_id == ministry_id)
    if dept_id:
        filters.append(Employee.department_id == dept_id)
    if status:
        filters.append(Employee.status == status)

    if filters:
        stmt = stmt.where(and_(*filters))

    return await paginate(db, stmt, page, per_page)


# ── Get one ──────────────────────────────────────────────────
@router.get("/{employee_id}")
async def get_employee(
    employee_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    emp = await db.get(Employee, employee_id)
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")

    # Employees can only see their own record
    if current_user.role == UserRole.EMPLOYEE:
        if current_user.employee_id != employee_id:
            raise HTTPException(status_code=403, detail="Access denied")

    return emp


# ── Create ───────────────────────────────────────────────────
@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_employee(
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role not in WRITE_ROLES:
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    emp = Employee(**payload)
    db.add(emp)
    await db.flush()
    return emp


# ── Update ───────────────────────────────────────────────────
@router.put("/{employee_id}")
async def update_employee(
    employee_id: int,
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role not in WRITE_ROLES:
        raise HTTPException(status_code=403, detail="Insufficient permissions")

    emp = await db.get(Employee, employee_id)
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")

    for key, value in payload.items():
        if hasattr(emp, key):
            setattr(emp, key, value)

    await db.flush()
    return emp


# ── Delete (soft) ────────────────────────────────────────────
@router.delete("/{employee_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_employee(
    employee_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role != UserRole.SUPER_ADMIN:
        raise HTTPException(status_code=403, detail="Only super admin can delete employees")

    emp = await db.get(Employee, employee_id)
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found")

    emp.status = EmployeeStatus.INACTIVE
    await db.flush()