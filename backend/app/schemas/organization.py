from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.organization import (
    AssignmentStatus,
    AvailabilityStatus,
    CalendarType,
    EmploymentType,
    ResponsibilityType,
    ShiftType,
)


class PodBase(BaseModel):
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=120)
    description: Optional[str] = None
    pod_lead_id: Optional[int] = None
    is_active: bool = True


class PodCreate(PodBase):
    pass


class PodUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    description: Optional[str] = None
    pod_lead_id: Optional[int] = None
    is_active: Optional[bool] = None


class PodResponse(PodBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    pod_lead_name: Optional[str] = None
    employee_count: int = 0
    active_employee_count: int = 0
    created_at: datetime
    updated_at: datetime


class SkillInput(BaseModel):
    process_id: int
    proficiency_level: str = "PROFICIENT"


class SkillResponse(BaseModel):
    process_id: int
    process_code: str
    process_name: str
    proficiency_level: str


class EmployeeBase(BaseModel):
    employee_code: str = Field(min_length=2, max_length=32)
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    phone: Optional[str] = Field(default=None, max_length=32)
    department: str = Field(default="Operations", max_length=100)
    designation: str = Field(default="CX Associate", max_length=100)
    pod_id: Optional[int] = None
    is_active: bool = True
    joining_date: date
    employment_type: EmploymentType = EmploymentType.FULL_TIME
    preferred_weekly_off: int = Field(default=6, ge=0, le=6)
    secondary_weekly_off: Optional[int] = Field(default=None, ge=0, le=6)
    max_assignments_per_day: int = Field(default=3, ge=1, le=8)
    max_working_days_per_week: int = Field(default=6, ge=1, le=7)
    availability_status: AvailabilityStatus = AvailabilityStatus.AVAILABLE


class EmployeeCreate(EmployeeBase):
    skill_process_ids: List[int] = Field(default_factory=list)


class EmployeeUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(default=None, max_length=32)
    department: Optional[str] = Field(default=None, max_length=100)
    designation: Optional[str] = Field(default=None, max_length=100)
    pod_id: Optional[int] = None
    is_active: Optional[bool] = None
    joining_date: Optional[date] = None
    employment_type: Optional[EmploymentType] = None
    preferred_weekly_off: Optional[int] = Field(default=None, ge=0, le=6)
    secondary_weekly_off: Optional[int] = Field(default=None, ge=0, le=6)
    max_assignments_per_day: Optional[int] = Field(default=None, ge=1, le=8)
    max_working_days_per_week: Optional[int] = Field(default=None, ge=1, le=7)
    availability_status: Optional[AvailabilityStatus] = None
    skill_process_ids: Optional[List[int]] = None


class EmployeeResponse(EmployeeBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    pod_name: Optional[str] = None
    is_pod_lead: bool = False
    skills: List[SkillResponse] = Field(default_factory=list)
    brand_names: List[str] = Field(default_factory=list)
    process_codes: List[str] = Field(default_factory=list)
    active_assignment_count: int = 0
    created_at: datetime
    updated_at: datetime


class BrandBase(BaseModel):
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=150)
    description: Optional[str] = None
    industry: str = Field(default="D2C Retail", max_length=100)
    is_active: bool = True


class BrandCreate(BrandBase):
    pass


class BrandUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    description: Optional[str] = None
    industry: Optional[str] = Field(default=None, max_length=100)
    is_active: Optional[bool] = None


class BrandResponse(BrandBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    assigned_employee_count: int = 0
    primary_employee_count: int = 0
    assigned_process_count: int = 0
    staffing_model: str = "UNASSIGNED"  # SINGLE_RESOURCE | MULTI_RESOURCE | UNASSIGNED
    process_codes: List[str] = Field(default_factory=list)
    employee_names: List[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ProcessBase(BaseModel):
    code: str = Field(min_length=2, max_length=32)
    name: str = Field(min_length=2, max_length=150)
    description: Optional[str] = None
    default_calendar_type: CalendarType = CalendarType.MON_SAT_NO_HOLIDAYS
    default_min_staffing: int = Field(default=1, ge=1, le=50)
    default_shift: ShiftType = ShiftType.GENERAL
    required_skills: List[str] = Field(default_factory=list)
    is_active: bool = True


class ProcessCreate(ProcessBase):
    pass


class ProcessUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    description: Optional[str] = None
    default_calendar_type: Optional[CalendarType] = None
    default_min_staffing: Optional[int] = Field(default=None, ge=1, le=50)
    default_shift: Optional[ShiftType] = None
    required_skills: Optional[List[str]] = None
    is_active: Optional[bool] = None


class ProcessResponse(ProcessBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    assigned_employee_count: int = 0
    brand_count: int = 0
    created_at: datetime
    updated_at: datetime


class AssignmentBase(BaseModel):
    employee_id: int
    brand_id: int
    process_id: int
    shift: ShiftType = ShiftType.GENERAL
    effective_start_date: date
    effective_end_date: Optional[date] = None
    status: AssignmentStatus = AssignmentStatus.ACTIVE
    responsibility_type: ResponsibilityType = ResponsibilityType.PRIMARY


class AssignmentCreate(AssignmentBase):
    pass


class AssignmentUpdate(BaseModel):
    shift: Optional[ShiftType] = None
    effective_start_date: Optional[date] = None
    effective_end_date: Optional[date] = None
    status: Optional[AssignmentStatus] = None
    responsibility_type: Optional[ResponsibilityType] = None


class AssignmentResponse(AssignmentBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_code: str = ""
    employee_name: str = ""
    pod_name: Optional[str] = None
    brand_code: str = ""
    brand_name: str = ""
    process_code: str = ""
    process_name: str = ""
    created_at: datetime
    updated_at: datetime
