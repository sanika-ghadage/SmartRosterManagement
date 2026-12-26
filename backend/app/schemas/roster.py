from datetime import date, datetime
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.roster import (
    ConflictResolutionStatus,
    ConflictSeverity,
    ConflictType,
    RosterEntrySource,
    RosterEntryStatus,
    RosterStatus,
)


class RosterGenerateRequest(BaseModel):
    month: int = Field(ge=1, le=12)
    year: int = Field(ge=2024, le=2035)
    name: Optional[str] = None
    notes: Optional[str] = None
    respect_max_weekly_days: bool = True


class RosterUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    notes: Optional[str] = None
    status: Optional[RosterStatus] = None


class RosterEntryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    roster_id: int
    date: date
    employee_id: int
    employee_code: str = ""
    employee_name: str = ""
    pod_id: Optional[int] = None
    pod_name: Optional[str] = None
    brand_id: Optional[int] = None
    brand_code: Optional[str] = None
    brand_name: Optional[str] = None
    process_id: Optional[int] = None
    process_code: Optional[str] = None
    process_name: Optional[str] = None
    shift: str
    entry_status: RosterEntryStatus
    source: RosterEntrySource
    notes: Optional[str] = None


class RosterEntryCreateRequest(BaseModel):
    date: date
    employee_id: int
    brand_id: Optional[int] = None
    process_id: Optional[int] = None
    shift: str = "GENERAL"
    entry_status: RosterEntryStatus = RosterEntryStatus.WORKING
    notes: Optional[str] = None
    dry_run: bool = False


class RosterEntryUpdateRequest(BaseModel):
    employee_id: Optional[int] = None
    brand_id: Optional[int] = None
    process_id: Optional[int] = None
    shift: Optional[str] = None
    entry_status: Optional[RosterEntryStatus] = None
    notes: Optional[str] = None
    dry_run: bool = False


class ConflictResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    roster_id: int
    date: date
    brand_id: Optional[int] = None
    brand_code: Optional[str] = None
    brand_name: Optional[str] = None
    process_id: Optional[int] = None
    process_code: Optional[str] = None
    process_name: Optional[str] = None
    employee_id: Optional[int] = None
    employee_code: Optional[str] = None
    employee_name: Optional[str] = None
    conflict_type: ConflictType
    severity: ConflictSeverity
    is_mandatory: bool
    description: str
    suggested_resolution: Optional[str] = None
    resolution_status: ConflictResolutionStatus
    resolution_notes: Optional[str] = None
    resolved_by_id: Optional[int] = None
    resolved_at: Optional[datetime] = None
    created_at: datetime


class ConflictResolveRequest(BaseModel):
    resolution_status: ConflictResolutionStatus = ConflictResolutionStatus.RESOLVED
    resolution_notes: Optional[str] = None


class BackupRecommendation(BaseModel):
    employee_id: int
    employee_code: str
    employee_name: str
    pod_name: Optional[str] = None
    match_reason: str
    current_assignments_on_date: int
    weekly_days_worked: int
    max_working_days_per_week: int
    is_already_assigned_to_brand: bool
    is_backup_assignment: bool
    score: float


class RosterSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    month: int
    year: int
    version: int
    status: RosterStatus
    generated_at: datetime
    validated_at: Optional[datetime] = None
    published_at: Optional[datetime] = None
    total_required_slots: int
    total_covered_slots: int
    coverage_percentage: float
    mandatory_conflict_count: int
    warning_count: int
    notes: Optional[str] = None


class RosterChangeLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    roster_id: int
    actor_name: Optional[str] = None
    action: str
    entry_date: Optional[date] = None
    employee_name: Optional[str] = None
    previous_value: Optional[dict] = None
    new_value: Optional[dict] = None
    summary: str
    created_at: datetime


class RosterDetailResponse(RosterSummaryResponse):
    entries: List[RosterEntryResponse] = Field(default_factory=list)
    conflicts: List[ConflictResponse] = Field(default_factory=list)
    change_logs: List[RosterChangeLogResponse] = Field(default_factory=list)


class ManualEditImpactResponse(BaseModel):
    dry_run: bool
    previous_entry: Optional[dict] = None
    new_entry: Optional[dict] = None
    coverage_before: float
    coverage_after: float
    mandatory_conflicts_before: int
    mandatory_conflicts_after: int
    newly_created_conflicts: List[ConflictResponse] = Field(default_factory=list)
    resolved_conflicts_count: int = 0
    saved_entry: Optional[RosterEntryResponse] = None
    roster_status: RosterStatus


class RegenerateAffectedRequest(BaseModel):
    dates: List[date] = Field(min_length=1)
    employee_id: Optional[int] = None
    brand_ids: Optional[List[int]] = None
    apply_changes: bool = True
    auto_assign_backup: bool = True
    reason: Optional[str] = None


class AffectedDateImpactItem(BaseModel):
    date: date
    brand_id: int
    brand_name: str
    process_id: int
    process_name: str
    required_staffing: int
    covered_before: int
    covered_after: int
    gap: int
    assigned_backup: Optional[str] = None
    recommended_backups: List[BackupRecommendation] = Field(default_factory=list)
    note: str


class RegenerateAffectedResponse(BaseModel):
    roster_id: int
    dates_processed: List[date]
    applied: bool
    coverage_before: float
    coverage_after: float
    mandatory_conflicts_before: int
    mandatory_conflicts_after: int
    impacts: List[AffectedDateImpactItem]
    summary: str


class CoverageSlotItem(BaseModel):
    date: date
    brand_id: int
    brand_name: str
    process_id: int
    process_name: str
    required: int
    actual: int
    gap: int
    coverage_percentage: float
    assigned_employees: List[str] = Field(default_factory=list)


class CoverageGroupSummary(BaseModel):
    id: int
    code: str
    name: str
    required_slots: int
    covered_slots: int
    gap_slots: int
    coverage_percentage: float
    gap_days_count: int = 0


class CoverageSummaryResponse(BaseModel):
    roster_id: Optional[int] = None
    month: Optional[int] = None
    year: Optional[int] = None
    total_required_slots: int
    total_covered_slots: int
    total_gap_slots: int
    coverage_percentage: float
    daily_coverage: List[Dict] = Field(default_factory=list)
    by_pod: List[CoverageGroupSummary] = Field(default_factory=list)
    by_brand: List[CoverageGroupSummary] = Field(default_factory=list)
    by_process: List[CoverageGroupSummary] = Field(default_factory=list)
