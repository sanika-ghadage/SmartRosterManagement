from datetime import date, datetime
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.calendar import (
    CompOffStatus,
    HolidayType,
    LeaveStatus,
    LeaveType,
    WeeklyOffPattern,
)
from app.models.organization import AvailabilityStatus, CalendarType, ShiftType


class OperatingRuleBase(BaseModel):
    brand_id: int
    process_id: int
    calendar_type: CalendarType = CalendarType.MON_SAT_NO_HOLIDAYS
    operating_weekdays: List[int] = Field(default_factory=lambda: [0, 1, 2, 3, 4, 5])
    operate_on_holidays: bool = False
    min_staffing_default: int = Field(default=1, ge=1, le=50)
    weekday_min_staffing: Dict[str, int] = Field(default_factory=dict)
    default_shift: ShiftType = ShiftType.GENERAL
    notes: Optional[str] = None
    is_active: bool = True

    @field_validator("operating_weekdays")
    @classmethod
    def validate_weekdays(cls, v: List[int]) -> List[int]:
        if not v:
            raise ValueError("At least one operating weekday must be specified")
        unique_sorted = sorted(set(v))
        if any(d < 0 or d > 6 for d in unique_sorted):
            raise ValueError("Weekdays must be between 0 (Monday) and 6 (Sunday)")
        return unique_sorted

    @field_validator("weekday_min_staffing")
    @classmethod
    def validate_weekday_min_staffing(cls, v: Dict[str, int]) -> Dict[str, int]:
        for key, val in v.items():
            if key not in {"0", "1", "2", "3", "4", "5", "6"}:
                raise ValueError("weekday_min_staffing keys must be '0'..'6'")
            if val < 1 or val > 50:
                raise ValueError("weekday_min_staffing values must be between 1 and 50")
        return v


class OperatingRuleCreate(OperatingRuleBase):
    pass


class OperatingRuleUpdate(BaseModel):
    calendar_type: Optional[CalendarType] = None
    operating_weekdays: Optional[List[int]] = None
    operate_on_holidays: Optional[bool] = None
    min_staffing_default: Optional[int] = Field(default=None, ge=1, le=50)
    weekday_min_staffing: Optional[Dict[str, int]] = None
    default_shift: Optional[ShiftType] = None
    notes: Optional[str] = None
    is_active: Optional[bool] = None

    @field_validator("operating_weekdays")
    @classmethod
    def validate_weekdays(cls, v: Optional[List[int]]) -> Optional[List[int]]:
        if v is None:
            return v
        if not v:
            raise ValueError("At least one operating weekday must be specified")
        unique_sorted = sorted(set(v))
        if any(d < 0 or d > 6 for d in unique_sorted):
            raise ValueError("Weekdays must be between 0 (Monday) and 6 (Sunday)")
        return unique_sorted

    @field_validator("weekday_min_staffing")
    @classmethod
    def validate_weekday_min_staffing(cls, v: Optional[Dict[str, int]]) -> Optional[Dict[str, int]]:
        if v is None:
            return v
        for key, val in v.items():
            if key not in {"0", "1", "2", "3", "4", "5", "6"}:
                raise ValueError("weekday_min_staffing keys must be '0'..'6'")
            if val < 1 or val > 50:
                raise ValueError("weekday_min_staffing values must be between 1 and 50")
        return v


class OperatingRuleResponse(OperatingRuleBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    brand_name: str = ""
    brand_code: str = ""
    process_name: str = ""
    process_code: str = ""
    created_at: datetime
    updated_at: datetime


class WeeklyOffRuleUpsert(BaseModel):
    employee_id: int
    preferred_day: int = Field(default=6, ge=0, le=6)
    secondary_day: Optional[int] = Field(default=None, ge=0, le=6)
    fixed_day_off: Optional[int] = Field(default=None, ge=0, le=6)
    days_off_per_week: int = Field(default=1, ge=1, le=3)
    pattern: WeeklyOffPattern = WeeklyOffPattern.COVERAGE_FIRST
    effective_from: date
    notes: Optional[str] = None


class WeeklyOffRuleResponse(WeeklyOffRuleUpsert):
    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_name: str = ""
    employee_code: str = ""
    created_at: datetime
    updated_at: datetime


class EmployeeAvailabilityUpsert(BaseModel):
    employee_id: int
    date: date
    status: AvailabilityStatus = AvailabilityStatus.UNAVAILABLE
    available_shifts: Optional[List[str]] = None
    reason: Optional[str] = None


class EmployeeAvailabilityResponse(EmployeeAvailabilityUpsert):
    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_name: str = ""
    employee_code: str = ""
    created_at: datetime
    updated_at: datetime


class HolidayBase(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    date: date
    description: Optional[str] = None
    holiday_type: HolidayType = HolidayType.NATIONAL
    is_global: bool = True
    brand_ids: List[int] = Field(default_factory=list)


class HolidayCreate(HolidayBase):
    pass


class HolidayUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    date: Optional[date] = None
    description: Optional[str] = None
    holiday_type: Optional[HolidayType] = None
    is_global: Optional[bool] = None
    brand_ids: Optional[List[int]] = None


class HolidayResponse(HolidayBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    brand_names: List[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class LeaveRequestCreate(BaseModel):
    employee_id: int
    leave_type: LeaveType
    start_date: date
    end_date: date
    reason: Optional[str] = None


class LeaveDecisionRequest(BaseModel):
    rejection_reason: Optional[str] = None


class LeaveRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_id: int
    employee_code: str = ""
    employee_name: str = ""
    pod_name: Optional[str] = None
    leave_type: LeaveType
    start_date: date
    end_date: date
    days_count: int = 1
    reason: Optional[str] = None
    status: LeaveStatus
    approved_by_id: Optional[int] = None
    approved_by_name: Optional[str] = None
    approved_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class CompOffCreate(BaseModel):
    employee_id: int
    earned_date: date
    expiry_date: Optional[date] = None
    reason: Optional[str] = None


class CompOffUpdate(BaseModel):
    used_date: Optional[date] = None
    status: Optional[CompOffStatus] = None
    reason: Optional[str] = None


class CompOffResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_id: int
    employee_code: str = ""
    employee_name: str = ""
    earned_date: date
    used_date: Optional[date] = None
    expiry_date: Optional[date] = None
    reason: Optional[str] = None
    status: CompOffStatus
    created_at: datetime
    updated_at: datetime
