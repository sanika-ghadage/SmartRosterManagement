from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import require_any_role, require_manager
from app.database import get_db
from app.models.calendar import LeaveStatus
from app.models.user import User, UserRole
from app.schemas.calendar import (
    CompOffCreate,
    CompOffResponse,
    CompOffUpdate,
    LeaveDecisionRequest,
    LeaveRequestCreate,
    LeaveRequestResponse,
)
from app.services import calendar_service

router = APIRouter(prefix="/leaves", tags=["Leaves & Comp-Offs"])


@router.get("", response_model=list[LeaveRequestResponse])
def list_leaves(
    employee_id: Optional[int] = Query(default=None),
    status: Optional[LeaveStatus] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_any_role),
):
    pod_id = None
    if current_user.role == UserRole.POD_LEAD and current_user.employee:
        pod_id = current_user.employee.pod_id
    return calendar_service.list_leaves(db, employee_id=employee_id, status=status, pod_id=pod_id)


@router.post("", response_model=LeaveRequestResponse, status_code=201)
def create_leave(
    payload: LeaveRequestCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_any_role),
):
    return calendar_service.create_leave(db, payload)


@router.put("/{leave_id}/approve", response_model=LeaveRequestResponse)
def approve_leave(
    leave_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_manager),
):
    return calendar_service.approve_leave(db, leave_id, current_user)


@router.put("/{leave_id}/reject", response_model=LeaveRequestResponse)
def reject_leave(
    leave_id: int,
    payload: LeaveDecisionRequest | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_manager),
):
    reason = payload.rejection_reason if payload else None
    return calendar_service.reject_leave(db, leave_id, current_user, reason)


@router.put("/{leave_id}/cancel", response_model=LeaveRequestResponse)
def cancel_leave(
    leave_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_manager),
):
    return calendar_service.cancel_leave(db, leave_id)


@router.get("/comp-offs", response_model=list[CompOffResponse])
def list_comp_offs(
    employee_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_any_role),
):
    return calendar_service.list_comp_offs(db, employee_id=employee_id)


@router.post("/comp-offs", response_model=CompOffResponse, status_code=201)
def create_comp_off(
    payload: CompOffCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_manager),
):
    return calendar_service.create_comp_off(db, payload, actor_id=current_user.id)


@router.put("/comp-offs/{comp_off_id}", response_model=CompOffResponse)
def update_comp_off(
    comp_off_id: int,
    payload: CompOffUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_manager),
):
    return calendar_service.update_comp_off(db, comp_off_id, payload)
