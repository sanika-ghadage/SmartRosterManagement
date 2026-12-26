from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import require_any_role, require_manager
from app.database import get_db
from app.models.user import User
from app.schemas.calendar import (
    EmployeeAvailabilityResponse,
    EmployeeAvailabilityUpsert,
    WeeklyOffRuleResponse,
    WeeklyOffRuleUpsert,
)
from app.schemas.common import MessageResponse
from app.services import calendar_service

router = APIRouter(prefix="/availability", tags=["Availability & Weekly Offs"])


@router.get("", response_model=list[EmployeeAvailabilityResponse])
def list_availability(
    employee_id: Optional[int] = Query(default=None),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_any_role),
):
    return calendar_service.list_availability(db, employee_id=employee_id, start_date=start_date, end_date=end_date)


@router.post("", response_model=EmployeeAvailabilityResponse)
def upsert_availability(
    payload: EmployeeAvailabilityUpsert,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_manager),
):
    return calendar_service.upsert_availability(db, payload, actor_id=current_user.id)


@router.delete("/{availability_id}", response_model=MessageResponse)
def delete_availability(
    availability_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_manager),
):
    calendar_service.delete_availability(db, availability_id)
    return MessageResponse(message="Availability override deleted")


@router.get("/weekly-off-rules", response_model=list[WeeklyOffRuleResponse])
def list_weekly_off_rules(
    db: Session = Depends(get_db),
    _: User = Depends(require_any_role),
):
    return calendar_service.list_weekly_off_rules(db)


@router.post("/weekly-off-rules", response_model=WeeklyOffRuleResponse)
def upsert_weekly_off_rule(
    payload: WeeklyOffRuleUpsert,
    db: Session = Depends(get_db),
    _: User = Depends(require_manager),
):
    return calendar_service.upsert_weekly_off_rule(db, payload)
