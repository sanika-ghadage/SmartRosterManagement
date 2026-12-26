from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import require_any_role, require_manager
from app.database import get_db
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.organization import EmployeeCreate, EmployeeResponse, EmployeeUpdate
from app.services import organization_service

router = APIRouter(prefix="/employees", tags=["Employees"])


@router.get("", response_model=PaginatedResponse[EmployeeResponse])
def list_employees(
    search: Optional[str] = Query(default=None),
    pod_id: Optional[int] = Query(default=None),
    brand_id: Optional[int] = Query(default=None),
    process_id: Optional[int] = Query(default=None),
    is_active: Optional[bool] = Query(default=None),
    sort_by: str = Query(default="employee_code"),
    sort_dir: str = Query(default="asc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(require_any_role),
):
    return organization_service.list_employees(
        db=db,
        search=search,
        pod_id=pod_id,
        brand_id=brand_id,
        process_id=process_id,
        is_active=is_active,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )


@router.get("/{employee_id}", response_model=EmployeeResponse)
def get_employee(
    employee_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_any_role),
):
    return organization_service.get_employee(db, employee_id)


@router.post("", response_model=EmployeeResponse, status_code=201)
def create_employee(
    payload: EmployeeCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_manager),
):
    return organization_service.create_employee(db, payload)


@router.put("/{employee_id}", response_model=EmployeeResponse)
def update_employee(
    employee_id: int,
    payload: EmployeeUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_manager),
):
    return organization_service.update_employee(db, employee_id, payload)


@router.delete("/{employee_id}")
def delete_employee(
    employee_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_manager),
):
    return organization_service.deactivate_or_delete_employee(db, employee_id)
