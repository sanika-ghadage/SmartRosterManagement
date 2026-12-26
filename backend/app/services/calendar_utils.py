"""Calendar, operating-rule, and shift-compatibility helpers shared by scheduling and validation."""

import calendar
from datetime import date
from typing import Dict, List, Optional, Set, Tuple

from app.models.calendar import (
    CompOff,
    CompOffStatus,
    EmployeeAvailability,
    Holiday,
    LeaveRequest,
    LeaveStatus,
    LeaveType,
    OperatingRule,
)
from app.models.organization import (
    Assignment,
    AssignmentStatus,
    AvailabilityStatus,
    CalendarType,
    Employee,
    ResponsibilityType,
    ShiftType,
)

WEEKDAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
WEEKDAY_SHORT = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

DEFAULT_WEEKDAYS_BY_CALENDAR: Dict[CalendarType, List[int]] = {
    CalendarType.DAYS_365: [0, 1, 2, 3, 4, 5, 6],
    CalendarType.DAILY_NO_HOLIDAYS: [0, 1, 2, 3, 4, 5, 6],
    CalendarType.MON_SAT_NO_HOLIDAYS: [0, 1, 2, 3, 4, 5],
    CalendarType.MON_FRI_NO_HOLIDAYS: [0, 1, 2, 3, 4],
    CalendarType.CUSTOM: [0, 1, 2, 3, 4, 5],
}


def get_month_dates(year: int, month: int) -> List[date]:
    """Return all calendar dates for a given (year, month) in ascending order."""
    _, num_days = calendar.monthrange(year, month)
    return [date(year, month, day) for day in range(1, num_days + 1)]


def shift_compatible(shift_a: str, shift_b: str) -> bool:
    """Determine whether an employee can hold two shifts on the same calendar date.

    Same shift (e.g., GENERAL + GENERAL) is compatible so single-resource brand
    specialists can cover CS, ACC, and NDR in one cohesive shift. FLEX is compatible
    with daytime shifts (MORNING, GENERAL, EVENING) but not NIGHT. Distinct fixed
    shifts (e.g., MORNING + EVENING or any daytime + NIGHT) are incompatible.
    """
    a = shift_a.upper() if shift_a else "GENERAL"
    b = shift_b.upper() if shift_b else "GENERAL"
    if a == "OFF" or b == "OFF":
        return False
    if a == b:
        return True
    pair = {a, b}
    if "FLEX" in pair and "NIGHT" not in pair:
        return True
    return False


def get_applicable_holiday_dates(holidays: List[Holiday]) -> Tuple[Set[date], Dict[int, Set[date]]]:
    """Split holidays into global holiday dates and brand-specific holiday dates."""
    global_dates: Set[date] = set()
    brand_dates: Dict[int, Set[date]] = {}
    for holiday in holidays:
        if holiday.is_global:
            global_dates.add(holiday.date)
        else:
            for brand in holiday.brands:
                brand_dates.setdefault(brand.id, set()).add(holiday.date)
    return global_dates, brand_dates


def is_holiday_for_brand(
    target_date: date,
    brand_id: int,
    global_dates: Set[date],
    brand_dates: Dict[int, Set[date]],
) -> bool:
    if target_date in global_dates:
        return True
    return target_date in brand_dates.get(brand_id, set())


def is_rule_operating_on_date(
    rule: OperatingRule,
    target_date: date,
    global_holiday_dates: Set[date],
    brand_holiday_dates: Dict[int, Set[date]],
) -> bool:
    """Evaluate whether a brand-process operating rule requires coverage on target_date."""
    if not rule.is_active:
        return False

    if rule.calendar_type == CalendarType.DAYS_365:
        return True

    weekday = target_date.weekday()
    allowed_weekdays = rule.operating_weekdays or DEFAULT_WEEKDAYS_BY_CALENDAR.get(
        rule.calendar_type, [0, 1, 2, 3, 4, 5]
    )
    if weekday not in allowed_weekdays:
        return False

    if rule.operate_on_holidays:
        return True

    return not is_holiday_for_brand(target_date, rule.brand_id, global_holiday_dates, brand_holiday_dates)


def get_required_staffing_for_date(rule: OperatingRule, target_date: date) -> int:
    """Return minimum staffing required by rule on target_date (respecting weekday overrides)."""
    weekday_key = str(target_date.weekday())
    if rule.weekday_min_staffing and weekday_key in rule.weekday_min_staffing:
        return int(rule.weekday_min_staffing[weekday_key])
    return int(rule.min_staffing_default)


def is_assignment_effective(assignment: Assignment, target_date: date) -> bool:
    if assignment.status != AssignmentStatus.ACTIVE:
        return False
    if assignment.effective_start_date > target_date:
        return False
    if assignment.effective_end_date is not None and assignment.effective_end_date < target_date:
        return False
    return True


def build_leave_maps(
    leaves: List[LeaveRequest],
    month_dates: List[date],
) -> Tuple[Dict[Tuple[int, date], LeaveRequest], Dict[Tuple[int, date], LeaveRequest]]:
    """Return (approved_leave_map, pending_leave_map) keyed by (employee_id, date)."""
    date_set = set(month_dates)
    approved: Dict[Tuple[int, date], LeaveRequest] = {}
    pending: Dict[Tuple[int, date], LeaveRequest] = {}
    for leave in leaves:
        if leave.status not in (LeaveStatus.APPROVED, LeaveStatus.PENDING):
            continue
        cursor = leave.start_date
        while cursor <= leave.end_date:
            if cursor in date_set:
                if leave.status == LeaveStatus.APPROVED:
                    approved[(leave.employee_id, cursor)] = leave
                elif leave.status == LeaveStatus.PENDING:
                    pending[(leave.employee_id, cursor)] = leave
            cursor = date.fromordinal(cursor.toordinal() + 1)
    return approved, pending


def build_comp_off_map(comp_offs: List[CompOff], month_dates: List[date]) -> Dict[Tuple[int, date], CompOff]:
    """Map used comp-off dates to CompOff records."""
    date_set = set(month_dates)
    result: Dict[Tuple[int, date], CompOff] = {}
    for co in comp_offs:
        if co.status == CompOffStatus.USED and co.used_date in date_set:
            result[(co.employee_id, co.used_date)] = co
    return result


def build_availability_map(
    overrides: List[EmployeeAvailability],
) -> Dict[Tuple[int, date], EmployeeAvailability]:
    return {(ov.employee_id, ov.date): ov for ov in overrides}


def get_employee_block_reason(
    employee: Employee,
    target_date: date,
    approved_leaves: Dict[Tuple[int, date], LeaveRequest],
    used_comp_offs: Dict[Tuple[int, date], CompOff],
    availability_map: Dict[Tuple[int, date], EmployeeAvailability],
    shift: Optional[str] = None,
) -> Optional[Tuple[str, str]]:
    """Return (entry_status, reason) if employee is mandatorily blocked on target_date, else None."""
    if not employee.is_active:
        return ("UNAVAILABLE", "Employee is inactive")
    if employee.joining_date > target_date:
        return ("UNAVAILABLE", f"Employee joining date is {employee.joining_date.isoformat()}")

    leave = approved_leaves.get((employee.id, target_date))
    if leave is not None:
        status_label = "COMP_OFF" if leave.leave_type == LeaveType.COMP_OFF else "LEAVE"
        reason_text = f"Approved {leave.leave_type.value.replace('_', ' ').title()} leave"
        if leave.reason:
            reason_text += f": {leave.reason}"
        return (status_label, reason_text)

    if (employee.id, target_date) in used_comp_offs:
        co = used_comp_offs[(employee.id, target_date)]
        return ("COMP_OFF", f"Approved Comp-Off redeemed (earned {co.earned_date.isoformat()})")

    override = availability_map.get((employee.id, target_date))
    if override is not None:
        if override.status in (AvailabilityStatus.UNAVAILABLE, AvailabilityStatus.ON_LEAVE):
            reason = override.reason or f"Marked {override.status.value} on availability calendar"
            return ("UNAVAILABLE", reason)
        if override.status == AvailabilityStatus.LIMITED and shift and override.available_shifts:
            allowed = {s.upper() for s in override.available_shifts}
            if shift.upper() not in allowed:
                return ("UNAVAILABLE", f"Limited availability excludes {shift} shift")

    if employee.availability_status == AvailabilityStatus.UNAVAILABLE and override is None:
        return ("UNAVAILABLE", "Employee global availability status is UNAVAILABLE")

    return None


def resolve_default_weekdays(calendar_type: CalendarType, custom_weekdays: Optional[List[int]] = None) -> List[int]:
    if calendar_type == CalendarType.CUSTOM and custom_weekdays:
        return sorted(set(custom_weekdays))
    return list(DEFAULT_WEEKDAYS_BY_CALENDAR.get(calendar_type, [0, 1, 2, 3, 4, 5]))


def shift_display_value(shift: ShiftType | str) -> str:
    return shift.value if isinstance(shift, ShiftType) else str(shift).upper()


def is_backup_assignment(assignment: Assignment) -> bool:
    return assignment.responsibility_type == ResponsibilityType.BACKUP
