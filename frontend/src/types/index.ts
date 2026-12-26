export type UserRole = "ADMIN" | "OPERATIONS_MANAGER" | "POD_LEAD";

export type ShiftType = "MORNING" | "GENERAL" | "EVENING" | "NIGHT" | "FLEX";
export type EmploymentType = "FULL_TIME" | "PART_TIME" | "CONTRACT";
export type AvailabilityStatus = "AVAILABLE" | "UNAVAILABLE" | "ON_LEAVE" | "LIMITED";
export type AssignmentStatus = "ACTIVE" | "INACTIVE";
export type ResponsibilityType = "PRIMARY" | "BACKUP";
export type CalendarType =
  | "DAYS_365"
  | "DAILY_NO_HOLIDAYS"
  | "MON_SAT_NO_HOLIDAYS"
  | "MON_FRI_NO_HOLIDAYS"
  | "CUSTOM";

export type LeaveType = "CASUAL" | "SICK" | "EMERGENCY" | "PLANNED" | "COMP_OFF";
export type LeaveStatus = "PENDING" | "APPROVED" | "REJECTED" | "CANCELLED";
export type HolidayType = "NATIONAL" | "REGIONAL" | "COMPANY" | "OPTIONAL" | "BRAND_SPECIFIC";
export type CompOffStatus = "AVAILABLE" | "USED" | "EXPIRED" | "CANCELLED";

export type RosterStatus = "DRAFT" | "VALIDATED" | "PUBLISHED" | "ARCHIVED";
export type RosterEntryStatus =
  | "WORKING"
  | "WEEKLY_OFF"
  | "LEAVE"
  | "HOLIDAY"
  | "COMP_OFF"
  | "UNAVAILABLE";
export type RosterEntrySource = "GENERATED" | "MANUAL" | "PARTIAL_REGEN";

export type ConflictSeverity = "CRITICAL" | "HIGH" | "MEDIUM" | "LOW";
export type ConflictResolutionStatus = "OPEN" | "RESOLVED" | "ACKNOWLEDGED";

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: UserRole;
  employee_id: number | null;
  pod_id: number | null;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in_minutes: number;
  user: User;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface Pod {
  id: number;
  code: string;
  name: string;
  description: string | null;
  pod_lead_id: number | null;
  pod_lead_name: string | null;
  is_active: boolean;
  employee_count: number;
  active_employee_count: number;
  created_at: string;
  updated_at: string;
}

export interface Skill {
  process_id: number;
  process_code: string;
  process_name: string;
  proficiency_level: string;
}

export interface Employee {
  id: number;
  employee_code: string;
  full_name: string;
  email: string;
  phone: string | null;
  department: string;
  designation: string;
  pod_id: number | null;
  pod_name: string | null;
  is_pod_lead: boolean;
  is_active: boolean;
  joining_date: string;
  employment_type: EmploymentType;
  preferred_weekly_off: number;
  secondary_weekly_off: number | null;
  max_assignments_per_day: number;
  max_working_days_per_week: number;
  availability_status: AvailabilityStatus;
  skills: Skill[];
  brand_names: string[];
  process_codes: string[];
  active_assignment_count: number;
  created_at: string;
  updated_at: string;
}

export interface Brand {
  id: number;
  code: string;
  name: string;
  description: string | null;
  industry: string;
  is_active: boolean;
  assigned_employee_count: number;
  primary_employee_count: number;
  assigned_process_count: number;
  staffing_model: "SINGLE_RESOURCE" | "MULTI_RESOURCE" | "UNASSIGNED";
  process_codes: string[];
  employee_names: string[];
  created_at: string;
  updated_at: string;
}

export interface Process {
  id: number;
  code: string;
  name: string;
  description: string | null;
  default_calendar_type: CalendarType;
  default_min_staffing: number;
  default_shift: ShiftType;
  required_skills: string[];
  is_active: boolean;
  assigned_employee_count: number;
  brand_count: number;
  created_at: string;
  updated_at: string;
}

export interface Assignment {
  id: number;
  employee_id: number;
  employee_code: string;
  employee_name: string;
  pod_name: string | null;
  brand_id: number;
  brand_code: string;
  brand_name: string;
  process_id: number;
  process_code: string;
  process_name: string;
  shift: ShiftType;
  effective_start_date: string;
  effective_end_date: string | null;
  status: AssignmentStatus;
  responsibility_type: ResponsibilityType;
  created_at: string;
  updated_at: string;
}

export interface OperatingRule {
  id: number;
  brand_id: number;
  brand_code: string;
  brand_name: string;
  process_id: number;
  process_code: string;
  process_name: string;
  calendar_type: CalendarType;
  operating_weekdays: number[];
  operate_on_holidays: boolean;
  min_staffing_default: number;
  weekday_min_staffing: Record<string, number>;
  default_shift: ShiftType;
  notes: string | null;
  is_active: boolean;
}

export interface WeeklyOffRule {
  id: number;
  employee_id: number;
  employee_code: string;
  employee_name: string;
  preferred_day: number;
  secondary_day: number | null;
  fixed_day_off: number | null;
  days_off_per_week: number;
  pattern: "FIXED" | "ROTATING" | "COVERAGE_FIRST";
  effective_from: string;
  notes: string | null;
}

export interface EmployeeAvailability {
  id: number;
  employee_id: number;
  employee_code: string;
  employee_name: string;
  date: string;
  status: AvailabilityStatus;
  available_shifts: string[] | null;
  reason: string | null;
}

export interface Holiday {
  id: number;
  name: string;
  date: string;
  description: string | null;
  holiday_type: HolidayType;
  is_global: boolean;
  brand_ids: number[];
  brand_names: string[];
}

export interface LeaveRequest {
  id: number;
  employee_id: number;
  employee_code: string;
  employee_name: string;
  pod_name: string | null;
  leave_type: LeaveType;
  start_date: string;
  end_date: string;
  days_count: number;
  reason: string | null;
  status: LeaveStatus;
  approved_by_name: string | null;
  approved_at: string | null;
  rejection_reason: string | null;
  created_at: string;
}

export interface CompOff {
  id: number;
  employee_id: number;
  employee_code: string;
  employee_name: string;
  earned_date: string;
  used_date: string | null;
  expiry_date: string | null;
  reason: string | null;
  status: CompOffStatus;
}

export interface RosterSummary {
  id: number;
  name: string;
  month: number;
  year: number;
  version: number;
  status: RosterStatus;
  generated_at: string;
  validated_at: string | null;
  published_at: string | null;
  total_required_slots: number;
  total_covered_slots: number;
  coverage_percentage: number;
  mandatory_conflict_count: number;
  warning_count: number;
  notes: string | null;
}

export interface RosterEntry {
  id: number;
  roster_id: number;
  date: string;
  employee_id: number;
  employee_code: string;
  employee_name: string;
  pod_id: number | null;
  pod_name: string | null;
  brand_id: number | null;
  brand_code: string | null;
  brand_name: string | null;
  process_id: number | null;
  process_code: string | null;
  process_name: string | null;
  shift: string;
  entry_status: RosterEntryStatus;
  source: RosterEntrySource;
  notes: string | null;
}

export interface SchedulingConflict {
  id: number;
  roster_id: number;
  date: string;
  brand_id: number | null;
  brand_code: string | null;
  brand_name: string | null;
  process_id: number | null;
  process_code: string | null;
  process_name: string | null;
  employee_id: number | null;
  employee_code: string | null;
  employee_name: string | null;
  conflict_type: string;
  severity: ConflictSeverity;
  is_mandatory: boolean;
  description: string;
  suggested_resolution: string | null;
  resolution_status: ConflictResolutionStatus;
  resolution_notes: string | null;
  created_at: string;
}

export interface RosterChangeLog {
  id: number;
  roster_id: number;
  actor_name: string | null;
  action: string;
  entry_date: string | null;
  employee_name: string | null;
  previous_value: Record<string, any> | null;
  new_value: Record<string, any> | null;
  summary: string;
  created_at: string;
}

export interface RosterDetail extends RosterSummary {
  entries: RosterEntry[];
  conflicts: SchedulingConflict[];
  change_logs: RosterChangeLog[];
}

export interface BackupRecommendation {
  employee_id: number;
  employee_code: string;
  employee_name: string;
  pod_name: string | null;
  match_reason: string;
  current_assignments_on_date: number;
  weekly_days_worked: number;
  max_working_days_per_week: number;
  is_already_assigned_to_brand: boolean;
  is_backup_assignment: boolean;
  score: number;
}

export interface ManualEditImpact {
  dry_run: boolean;
  previous_entry: Record<string, any> | null;
  new_entry: Record<string, any> | null;
  coverage_before: number;
  coverage_after: number;
  mandatory_conflicts_before: number;
  mandatory_conflicts_after: number;
  newly_created_conflicts: SchedulingConflict[];
  resolved_conflicts_count: number;
  saved_entry: RosterEntry | null;
  roster_status: RosterStatus;
}

export interface RegenerateAffectedResponse {
  roster_id: number;
  dates_processed: string[];
  applied: boolean;
  coverage_before: number;
  coverage_after: number;
  mandatory_conflicts_before: number;
  mandatory_conflicts_after: number;
  impacts: Array<{
    date: string;
    brand_id: number;
    brand_name: string;
    process_id: number;
    process_name: string;
    required_staffing: number;
    covered_before: number;
    covered_after: number;
    gap: number;
    assigned_backup: string | null;
    recommended_backups: BackupRecommendation[];
    note: string;
  }>;
  summary: string;
}

export interface CoverageGroupSummary {
  id: number;
  code: string;
  name: string;
  required_slots: number;
  covered_slots: number;
  gap_slots: number;
  coverage_percentage: number;
  gap_days_count: number;
}

export interface CoverageSummary {
  roster_id: number | null;
  month: number | null;
  year: number | null;
  total_required_slots: number;
  total_covered_slots: number;
  total_gap_slots: number;
  coverage_percentage: number;
  daily_coverage: Array<{
    date: string;
    required: number;
    covered: number;
    gap: number;
    coverage_percentage: number;
  }>;
  by_pod: CoverageGroupSummary[];
  by_brand: CoverageGroupSummary[];
  by_process: CoverageGroupSummary[];
}

export interface DashboardSummary {
  total_employees: number;
  active_employees: number;
  total_brands: number;
  total_pods: number;
  total_processes: number;
  working_today: number;
  on_leave_today: number;
  on_weekly_off_today: number;
  total_conflicts: number;
  mandatory_conflicts: number;
  pending_leaves: number;
  coverage_percentage: number;
  active_roster_id: number | null;
  active_roster_name: string | null;
  active_roster_status: RosterStatus | null;
  reference_date: string;
}

export interface DashboardAnalytics {
  employees_by_pod: Array<{ name: string; code: string; employees: number }>;
  employees_by_brand: Array<{ name: string; code: string; employees: number }>;
  employees_by_process: Array<{ name: string; code: string; employees: number }>;
  working_vs_off: Array<{ name: string; value: number; color: string }>;
  daily_staffing: Array<{
    date: string;
    day: number;
    required: number;
    covered: number;
    gap: number;
    working: number;
    off: number;
    leave: number;
  }>;
  coverage_by_brand: CoverageGroupSummary[];
  alerts: {
    understaffed_brands: CoverageGroupSummary[];
    process_gaps: CoverageGroupSummary[];
    overlapping_conflicts: Array<{ id: number; date: string; type: string; severity: string; description: string }>;
    upcoming_leaves: Array<{
      id: number;
      employee_id: number;
      employee_name: string;
      leave_type: string;
      status: string;
      start_date: string;
      end_date: string;
    }>;
    open_conflicts: Array<{
      id: number;
      date: string;
      type: string;
      severity: string;
      is_mandatory: boolean;
      description: string;
    }>;
  };
}
