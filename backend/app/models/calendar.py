import enum
from datetime import date, datetime
from typing import List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Table,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.base import TimestampMixin
from app.models.organization import AvailabilityStatus, Brand, CalendarType, Employee, Process, ShiftType

holiday_brands = Table(
    "holiday_brands",
    Base.metadata,
    Column("holiday_id", ForeignKey("holidays.id", ondelete="CASCADE"), primary_key=True),
    Column("brand_id", ForeignKey("brands.id", ondelete="CASCADE"), primary_key=True),
)


class WeeklyOffPattern(str, enum.Enum):
    FIXED = "FIXED"
    ROTATING = "ROTATING"
    COVERAGE_FIRST = "COVERAGE_FIRST"


class HolidayType(str, enum.Enum):
    NATIONAL = "NATIONAL"
    REGIONAL = "REGIONAL"
    COMPANY = "COMPANY"
    OPTIONAL = "OPTIONAL"
    BRAND_SPECIFIC = "BRAND_SPECIFIC"


class LeaveType(str, enum.Enum):
    CASUAL = "CASUAL"
    SICK = "SICK"
    EMERGENCY = "EMERGENCY"
    PLANNED = "PLANNED"
    COMP_OFF = "COMP_OFF"


class LeaveStatus(str, enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"


class CompOffStatus(str, enum.Enum):
    AVAILABLE = "AVAILABLE"
    USED = "USED"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"


class OperatingRule(TimestampMixin, Base):
    __tablename__ = "operating_rules"
    __table_args__ = (
        UniqueConstraint("brand_id", "process_id", name="uq_operating_rule_brand_process"),
        Index("ix_operating_rules_brand_active", "brand_id", "is_active"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    brand_id: Mapped[int] = mapped_column(ForeignKey("brands.id", ondelete="CASCADE"), nullable=False)
    process_id: Mapped[int] = mapped_column(ForeignKey("processes.id", ondelete="CASCADE"), nullable=False)
    calendar_type: Mapped[CalendarType] = mapped_column(
        Enum(CalendarType, native_enum=False, length=32),
        default=CalendarType.MON_SAT_NO_HOLIDAYS,
        nullable=False,
    )
    # List of weekday ints: 0=Monday .. 6=Sunday
    operating_weekdays: Mapped[list] = mapped_column(JSON, default=lambda: [0, 1, 2, 3, 4, 5], nullable=False)
    operate_on_holidays: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    min_staffing_default: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    # Optional per-weekday minimum staffing override, e.g. {"0": 2, "6": 1}
    weekday_min_staffing: Mapped[Optional[dict]] = mapped_column(JSON, default=dict, nullable=True)
    default_shift: Mapped[ShiftType] = mapped_column(
        Enum(ShiftType, native_enum=False, length=24),
        default=ShiftType.GENERAL,
        nullable=False,
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    brand: Mapped["Brand"] = relationship("Brand", back_populates="operating_rules")
    process: Mapped["Process"] = relationship("Process", back_populates="operating_rules")


class WeeklyOffRule(TimestampMixin, Base):
    __tablename__ = "weekly_off_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    preferred_day: Mapped[int] = mapped_column(Integer, default=6, nullable=False)  # 0=Mon..6=Sun
    secondary_day: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    fixed_day_off: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    days_off_per_week: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    pattern: Mapped[WeeklyOffPattern] = mapped_column(
        Enum(WeeklyOffPattern, native_enum=False, length=24),
        default=WeeklyOffPattern.COVERAGE_FIRST,
        nullable=False,
    )
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    employee: Mapped["Employee"] = relationship("Employee", back_populates="weekly_off_rule")


class EmployeeAvailability(TimestampMixin, Base):
    __tablename__ = "employee_availability"
    __table_args__ = (
        UniqueConstraint("employee_id", "date", name="uq_employee_availability_date"),
        Index("ix_employee_availability_date_status", "date", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    status: Mapped[AvailabilityStatus] = mapped_column(
        Enum(AvailabilityStatus, native_enum=False, length=24),
        default=AvailabilityStatus.UNAVAILABLE,
        nullable=False,
    )
    available_shifts: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    employee: Mapped["Employee"] = relationship("Employee", back_populates="availability_overrides")


class Holiday(TimestampMixin, Base):
    __tablename__ = "holidays"
    __table_args__ = (Index("ix_holidays_date", "date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    holiday_type: Mapped[HolidayType] = mapped_column(
        Enum(HolidayType, native_enum=False, length=24),
        default=HolidayType.NATIONAL,
        nullable=False,
    )
    is_global: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    brands: Mapped[List["Brand"]] = relationship(
        "Brand",
        secondary=holiday_brands,
        back_populates="holidays",
    )


class LeaveRequest(TimestampMixin, Base):
    __tablename__ = "leave_requests"
    __table_args__ = (
        Index("ix_leave_requests_employee_dates", "employee_id", "start_date", "end_date"),
        Index("ix_leave_requests_status_dates", "status", "start_date", "end_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    leave_type: Mapped[LeaveType] = mapped_column(
        Enum(LeaveType, native_enum=False, length=24),
        nullable=False,
    )
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[LeaveStatus] = mapped_column(
        Enum(LeaveStatus, native_enum=False, length=24),
        default=LeaveStatus.PENDING,
        nullable=False,
    )
    approved_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    employee: Mapped["Employee"] = relationship("Employee", back_populates="leave_requests")


class CompOff(TimestampMixin, Base):
    __tablename__ = "comp_offs"
    __table_args__ = (Index("ix_comp_offs_employee_status", "employee_id", "status"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    earned_date: Mapped[date] = mapped_column(Date, nullable=False)
    used_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    expiry_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[CompOffStatus] = mapped_column(
        Enum(CompOffStatus, native_enum=False, length=24),
        default=CompOffStatus.AVAILABLE,
        nullable=False,
    )
    approved_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    employee: Mapped["Employee"] = relationship("Employee", back_populates="comp_offs")
