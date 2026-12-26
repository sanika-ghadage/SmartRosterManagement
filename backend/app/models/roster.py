import enum
from datetime import date, datetime
from typing import List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.base import TimestampMixin, utcnow


class RosterStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    VALIDATED = "VALIDATED"
    PUBLISHED = "PUBLISHED"
    ARCHIVED = "ARCHIVED"


class RosterEntryStatus(str, enum.Enum):
    WORKING = "WORKING"
    WEEKLY_OFF = "WEEKLY_OFF"
    LEAVE = "LEAVE"
    HOLIDAY = "HOLIDAY"
    COMP_OFF = "COMP_OFF"
    UNAVAILABLE = "UNAVAILABLE"


class RosterEntrySource(str, enum.Enum):
    GENERATED = "GENERATED"
    MANUAL = "MANUAL"
    PARTIAL_REGEN = "PARTIAL_REGEN"


class ConflictSeverity(str, enum.Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class ConflictResolutionStatus(str, enum.Enum):
    OPEN = "OPEN"
    RESOLVED = "RESOLVED"
    ACKNOWLEDGED = "ACKNOWLEDGED"


class ConflictType(str, enum.Enum):
    COVERAGE_MISSING = "COVERAGE_MISSING"
    NO_AVAILABLE_EMPLOYEE = "NO_AVAILABLE_EMPLOYEE"
    INSUFFICIENT_STAFFING = "INSUFFICIENT_STAFFING"
    ASSIGNED_ON_LEAVE = "ASSIGNED_ON_LEAVE"
    ASSIGNED_ON_WEEKLY_OFF = "ASSIGNED_ON_WEEKLY_OFF"
    ASSIGNED_ON_HOLIDAY = "ASSIGNED_ON_HOLIDAY"
    ASSIGNED_WHEN_UNAVAILABLE = "ASSIGNED_WHEN_UNAVAILABLE"
    OVERLAPPING_INCOMPATIBLE_SHIFTS = "OVERLAPPING_INCOMPATIBLE_SHIFTS"
    DUPLICATE_ENTRY = "DUPLICATE_ENTRY"
    INVALID_ASSIGNMENT = "INVALID_ASSIGNMENT"
    MAX_DAILY_LOAD_EXCEEDED = "MAX_DAILY_LOAD_EXCEEDED"
    MAX_WEEKLY_DAYS_EXCEEDED = "MAX_WEEKLY_DAYS_EXCEEDED"
    AVAILABILITY_CHANGE_GAP = "AVAILABILITY_CHANGE_GAP"
    PENDING_LEAVE_RISK = "PENDING_LEAVE_RISK"
    PREFERENCE_VIOLATION = "PREFERENCE_VIOLATION"


class Roster(TimestampMixin, Base):
    __tablename__ = "rosters"
    __table_args__ = (
        UniqueConstraint("month", "year", "version", name="uq_roster_month_year_version"),
        Index("ix_rosters_year_month_status", "year", "month", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    month: Mapped[int] = mapped_column(Integer, nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[RosterStatus] = mapped_column(
        Enum(RosterStatus, native_enum=False, length=24),
        default=RosterStatus.DRAFT,
        nullable=False,
    )
    generated_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    validated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    published_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    total_required_slots: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_covered_slots: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    coverage_percentage: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    mandatory_conflict_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    warning_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    entries: Mapped[List["RosterEntry"]] = relationship(
        "RosterEntry",
        back_populates="roster",
        cascade="all, delete-orphan",
    )
    conflicts: Mapped[List["SchedulingConflict"]] = relationship(
        "SchedulingConflict",
        back_populates="roster",
        cascade="all, delete-orphan",
    )
    change_logs: Mapped[List["RosterChangeLog"]] = relationship(
        "RosterChangeLog",
        back_populates="roster",
        cascade="all, delete-orphan",
    )


class RosterEntry(TimestampMixin, Base):
    __tablename__ = "roster_entries"
    __table_args__ = (
        Index("ix_roster_entries_roster_date", "roster_id", "date"),
        Index("ix_roster_entries_roster_emp_date", "roster_id", "employee_id", "date"),
        Index("ix_roster_entries_roster_brand_proc_date", "roster_id", "brand_id", "process_id", "date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    roster_id: Mapped[int] = mapped_column(ForeignKey("rosters.id", ondelete="CASCADE"), nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    brand_id: Mapped[Optional[int]] = mapped_column(ForeignKey("brands.id", ondelete="SET NULL"), nullable=True)
    process_id: Mapped[Optional[int]] = mapped_column(ForeignKey("processes.id", ondelete="SET NULL"), nullable=True)
    shift: Mapped[str] = mapped_column(String(24), default="GENERAL", nullable=False)
    entry_status: Mapped[RosterEntryStatus] = mapped_column(
        Enum(RosterEntryStatus, native_enum=False, length=24),
        default=RosterEntryStatus.WORKING,
        nullable=False,
    )
    source: Mapped[RosterEntrySource] = mapped_column(
        Enum(RosterEntrySource, native_enum=False, length=24),
        default=RosterEntrySource.GENERATED,
        nullable=False,
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    roster: Mapped["Roster"] = relationship("Roster", back_populates="entries")


class SchedulingConflict(TimestampMixin, Base):
    __tablename__ = "scheduling_conflicts"
    __table_args__ = (
        Index("ix_conflicts_roster_status_severity", "roster_id", "resolution_status", "severity"),
        Index("ix_conflicts_roster_date", "roster_id", "date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    roster_id: Mapped[int] = mapped_column(ForeignKey("rosters.id", ondelete="CASCADE"), nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    brand_id: Mapped[Optional[int]] = mapped_column(ForeignKey("brands.id", ondelete="SET NULL"), nullable=True)
    process_id: Mapped[Optional[int]] = mapped_column(ForeignKey("processes.id", ondelete="SET NULL"), nullable=True)
    employee_id: Mapped[Optional[int]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True)
    conflict_type: Mapped[ConflictType] = mapped_column(
        Enum(ConflictType, native_enum=False, length=48),
        nullable=False,
    )
    severity: Mapped[ConflictSeverity] = mapped_column(
        Enum(ConflictSeverity, native_enum=False, length=16),
        nullable=False,
    )
    is_mandatory: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    suggested_resolution: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    resolution_status: Mapped[ConflictResolutionStatus] = mapped_column(
        Enum(ConflictResolutionStatus, native_enum=False, length=24),
        default=ConflictResolutionStatus.OPEN,
        nullable=False,
    )
    resolution_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    resolved_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    roster: Mapped["Roster"] = relationship("Roster", back_populates="conflicts")


class RosterChangeLog(Base):
    __tablename__ = "roster_change_logs"
    __table_args__ = (Index("ix_change_logs_roster_created", "roster_id", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    roster_id: Mapped[int] = mapped_column(ForeignKey("rosters.id", ondelete="CASCADE"), nullable=False)
    actor_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    entry_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    employee_id: Mapped[Optional[int]] = mapped_column(ForeignKey("employees.id", ondelete="SET NULL"), nullable=True)
    previous_value: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    new_value: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    roster: Mapped["Roster"] = relationship("Roster", back_populates="change_logs")
