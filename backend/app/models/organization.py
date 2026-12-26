import enum
from datetime import date
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.base import TimestampMixin

if TYPE_CHECKING:
    from app.models.calendar import (
        CompOff,
        EmployeeAvailability,
        Holiday,
        LeaveRequest,
        OperatingRule,
        WeeklyOffRule,
    )
    from app.models.user import User


class ShiftType(str, enum.Enum):
    MORNING = "MORNING"
    GENERAL = "GENERAL"
    EVENING = "EVENING"
    NIGHT = "NIGHT"
    FLEX = "FLEX"


class EmploymentType(str, enum.Enum):
    FULL_TIME = "FULL_TIME"
    PART_TIME = "PART_TIME"
    CONTRACT = "CONTRACT"


class AvailabilityStatus(str, enum.Enum):
    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"
    ON_LEAVE = "ON_LEAVE"
    LIMITED = "LIMITED"


class AssignmentStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"


class ResponsibilityType(str, enum.Enum):
    PRIMARY = "PRIMARY"
    BACKUP = "BACKUP"


class CalendarType(str, enum.Enum):
    DAYS_365 = "DAYS_365"
    DAILY_NO_HOLIDAYS = "DAILY_NO_HOLIDAYS"
    MON_SAT_NO_HOLIDAYS = "MON_SAT_NO_HOLIDAYS"
    MON_FRI_NO_HOLIDAYS = "MON_FRI_NO_HOLIDAYS"
    CUSTOM = "CUSTOM"


class Pod(TimestampMixin, Base):
    __tablename__ = "pods"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    pod_lead_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("employees.id", ondelete="SET NULL", use_alter=True, name="fk_pods_pod_lead_id"),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    employees: Mapped[List["Employee"]] = relationship(
        "Employee",
        back_populates="pod",
        foreign_keys="Employee.pod_id",
    )
    pod_lead: Mapped[Optional["Employee"]] = relationship(
        "Employee",
        foreign_keys=[pod_lead_id],
        post_update=True,
    )


class Employee(TimestampMixin, Base):
    __tablename__ = "employees"
    __table_args__ = (
        Index("ix_employees_pod_active", "pod_id", "is_active"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), index=True, nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    department: Mapped[str] = mapped_column(String(100), default="Operations", nullable=False)
    designation: Mapped[str] = mapped_column(String(100), default="CX Associate", nullable=False)
    pod_id: Mapped[Optional[int]] = mapped_column(ForeignKey("pods.id", ondelete="SET NULL"), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    joining_date: Mapped[date] = mapped_column(Date, nullable=False)
    employment_type: Mapped[EmploymentType] = mapped_column(
        Enum(EmploymentType, native_enum=False, length=24),
        default=EmploymentType.FULL_TIME,
        nullable=False,
    )
    preferred_weekly_off: Mapped[int] = mapped_column(Integer, default=6, nullable=False)  # 0=Mon..6=Sun
    secondary_weekly_off: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    max_assignments_per_day: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    max_working_days_per_week: Mapped[int] = mapped_column(Integer, default=6, nullable=False)
    availability_status: Mapped[AvailabilityStatus] = mapped_column(
        Enum(AvailabilityStatus, native_enum=False, length=24),
        default=AvailabilityStatus.AVAILABLE,
        nullable=False,
    )

    pod: Mapped[Optional["Pod"]] = relationship(
        "Pod",
        back_populates="employees",
        foreign_keys=[pod_id],
    )
    user: Mapped[Optional["User"]] = relationship("User", back_populates="employee", uselist=False)
    process_skills: Mapped[List["EmployeeProcessSkill"]] = relationship(
        "EmployeeProcessSkill",
        back_populates="employee",
        cascade="all, delete-orphan",
    )
    assignments: Mapped[List["Assignment"]] = relationship(
        "Assignment",
        back_populates="employee",
        cascade="all, delete-orphan",
    )
    weekly_off_rule: Mapped[Optional["WeeklyOffRule"]] = relationship(
        "WeeklyOffRule",
        back_populates="employee",
        uselist=False,
        cascade="all, delete-orphan",
    )
    availability_overrides: Mapped[List["EmployeeAvailability"]] = relationship(
        "EmployeeAvailability",
        back_populates="employee",
        cascade="all, delete-orphan",
    )
    leave_requests: Mapped[List["LeaveRequest"]] = relationship(
        "LeaveRequest",
        back_populates="employee",
        cascade="all, delete-orphan",
    )
    comp_offs: Mapped[List["CompOff"]] = relationship(
        "CompOff",
        back_populates="employee",
        cascade="all, delete-orphan",
    )


class Brand(TimestampMixin, Base):
    __tablename__ = "brands"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(150), unique=True, index=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    industry: Mapped[str] = mapped_column(String(100), default="D2C Retail", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    assignments: Mapped[List["Assignment"]] = relationship("Assignment", back_populates="brand")
    operating_rules: Mapped[List["OperatingRule"]] = relationship(
        "OperatingRule",
        back_populates="brand",
        cascade="all, delete-orphan",
    )
    holidays: Mapped[List["Holiday"]] = relationship(
        "Holiday",
        secondary="holiday_brands",
        back_populates="brands",
    )


class Process(TimestampMixin, Base):
    __tablename__ = "processes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    default_calendar_type: Mapped[CalendarType] = mapped_column(
        Enum(CalendarType, native_enum=False, length=32),
        default=CalendarType.MON_SAT_NO_HOLIDAYS,
        nullable=False,
    )
    default_min_staffing: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    default_shift: Mapped[ShiftType] = mapped_column(
        Enum(ShiftType, native_enum=False, length=24),
        default=ShiftType.GENERAL,
        nullable=False,
    )
    required_skills: Mapped[Optional[list]] = mapped_column(JSON, default=list, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    assignments: Mapped[List["Assignment"]] = relationship("Assignment", back_populates="process")
    operating_rules: Mapped[List["OperatingRule"]] = relationship("OperatingRule", back_populates="process")
    employee_skills: Mapped[List["EmployeeProcessSkill"]] = relationship(
        "EmployeeProcessSkill",
        back_populates="process",
        cascade="all, delete-orphan",
    )


class EmployeeProcessSkill(Base):
    __tablename__ = "employee_process_skills"
    __table_args__ = (UniqueConstraint("employee_id", "process_id", name="uq_employee_process_skill"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    process_id: Mapped[int] = mapped_column(ForeignKey("processes.id", ondelete="CASCADE"), nullable=False, index=True)
    proficiency_level: Mapped[str] = mapped_column(String(24), default="PROFICIENT", nullable=False)

    employee: Mapped["Employee"] = relationship("Employee", back_populates="process_skills")
    process: Mapped["Process"] = relationship("Process", back_populates="employee_skills")


class Assignment(TimestampMixin, Base):
    __tablename__ = "assignments"
    __table_args__ = (
        UniqueConstraint(
            "employee_id",
            "brand_id",
            "process_id",
            "shift",
            "effective_start_date",
            name="uq_assignment_unique_slot",
        ),
        Index("ix_assignments_brand_process_status", "brand_id", "process_id", "status"),
        Index("ix_assignments_employee_status", "employee_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    brand_id: Mapped[int] = mapped_column(ForeignKey("brands.id", ondelete="CASCADE"), nullable=False)
    process_id: Mapped[int] = mapped_column(ForeignKey("processes.id", ondelete="CASCADE"), nullable=False)
    shift: Mapped[ShiftType] = mapped_column(
        Enum(ShiftType, native_enum=False, length=24),
        default=ShiftType.GENERAL,
        nullable=False,
    )
    effective_start_date: Mapped[date] = mapped_column(Date, nullable=False)
    effective_end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[AssignmentStatus] = mapped_column(
        Enum(AssignmentStatus, native_enum=False, length=24),
        default=AssignmentStatus.ACTIVE,
        nullable=False,
    )
    responsibility_type: Mapped[ResponsibilityType] = mapped_column(
        Enum(ResponsibilityType, native_enum=False, length=24),
        default=ResponsibilityType.PRIMARY,
        nullable=False,
    )

    employee: Mapped["Employee"] = relationship("Employee", back_populates="assignments")
    brand: Mapped["Brand"] = relationship("Brand", back_populates="assignments")
    process: Mapped["Process"] = relationship("Process", back_populates="assignments")
