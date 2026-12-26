from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import require_any_role, require_manager
from app.database import get_db
from app.models.user import User
from app.schemas.calendar import HolidayCreate, HolidayResponse, HolidayUpdate
from app.schemas.common import MessageResponse
from app.services import calendar_service

router = APIRouter(prefix="/holidays", tags=["Holidays"])


@router.get("", response_model=list[HolidayResponse])
def list_holidays(
    year: Optional[int] = Query(default=None),
    month: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_any_role),
):
    return calendar_service.list_holidays(db, year=year, month=month)


@router.post("", response_model=HolidayResponse, status_code=201)
def create_holiday(
    payload: HolidayCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_manager),
):
    return calendar_service.create_holiday(db, payload)


@router.put("/{holiday_id}", response_model=HolidayResponse)
def update_holiday(
    holiday_id: int,
    payload: HolidayUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_manager),
):
    return calendar_service.update_holiday(db, holiday_id, payload)


@router.delete("/{holiday_id}", response_model=MessageResponse)
def delete_holiday(
    holiday_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_manager),
):
    calendar_service.delete_holiday(db, holiday_id)
    return MessageResponse(message="Holiday deleted")
