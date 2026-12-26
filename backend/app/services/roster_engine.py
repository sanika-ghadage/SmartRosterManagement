"""Deterministic constraint-aware greedy monthly roster generation engine.

Key properties:
- Zero randomness: identical database state and inputs produce identical schedules.
- Employee-day coherent weekly offs: a single-resource brand specialist is never
  given CS off on Monday and ACC off on Tuesday.
- Multi-process consolidation: employees already working a shift on date `d` get
  an affinity bonus to cover their remaining processes for the same brand on the
  same compatible shift (up to `max_assignments_per_day`).
- Mandatory vs soft constraints: required client coverage takes priority over
  preferred weekly-off days (emitting a soft PREFERENCE_VIOLATION warning).
  Approved leaves, comp-offs, unavailability, and incompatible shifts are NEVER
  silently violated.
- Honest conflict reporting: pigeonhole impossibilities (e.g., 1 employee assigned
  to a 365-day brand with max 6 working days/week) leave an explicit gap and emit
  a CRITICAL conflict with backup recommendations rather than hiding it.
"""

from collections import defaultdict
from datetime import date
from typing import Dict, List, Optional, Set, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.calendar import (
    CompOff,
    EmployeeAvailability,
    Holiday,
    LeaveRequest,
    OperatingRule,
)
from app.models.organization import (
    Assignment,
    AssignmentStatus,
    Brand,
    Employee,
    Process,
    ResponsibilityType,
)
from app.models.roster import (
    Roster,
    RosterChangeLog,
    RosterEntry,
    RosterEntrySource,
    RosterEntryStatus,
    RosterStatus,
)
from app.services.calendar_utils import (
    build_availability_map,
    build_comp_off_map,
    build_leave_maps,
    get_applicable_holiday_dates,
    get_employee_block_reason,
    get_month_dates,
    get_required_staffing_for_date,
    is_assignment_effective,
    is_rule_operating_on_date,
    shift_compatible,
)
from app.services.validation_engine import recommend_backups, validate_roster


class _Requirement:
    __slots__ = ("date", "rule", "brand", "process", "required", "shift", "eligible_emp_ids", "is_single_resource")

    def __init__(
        self,
        target_date: date,
        rule: OperatingRule,
        brand: Brand,
        process: Process,
        required: int,
        shift: str,
        eligible_emp_ids: List[int],
        is_single_resource: bool,
    ):
        self.date = target_date
        self.rule = rule
        self.brand = brand
        self.process = process
        self.required = required
        self.shift = shift
        self.eligible_emp_ids = eligible_emp_ids
        self.is_single_resource = is_single_resource


def generate_monthly_roster(
    db: Session,
    year: int,
    month: int,
    name: Optional[str] = None,
    notes: Optional[str] = None,
    generated_by_id: Optional[int] = None,
    respect_max_weekly_days: bool = True,
) -> Roster:
    """Generate a new versioned monthly roster draft deterministically and run validation."""
    month_dates = get_month_dates(year, month)

    # Determine next version number for (year, month)
    existing_versions = list(
        db.scalars(select(Roster.version).where(Roster.year == year, Roster.month == month))
    )
    next_version = (max(existing_versions) + 1) if existing_versions else 1
    month_label = date(year, month, 1).strftime("%B %Y")
    roster_name = name or f"{month_label} Roster (v{next_version})"

    roster = Roster(
        name=roster_name,
        month=month,
        year=year,
        version=next_version,
        status=RosterStatus.DRAFT,
        generated_by_id=generated_by_id,
        notes=notes,
    )
    db.add(roster)
    db.flush()

    # Step 1: Load active employees, brands, processes, assignments, rules, holidays, leaves
    employees = {
        e.id: e
        for e in db.scalars(
            select(Employee)
            .where(Employee.is_active.is_(True))
            .options(joinedload(Employee.weekly_off_rule), joinedload(Employee.process_skills))
            .order_by(Employee.employee_code)
        ).unique()
    }
    brands = {b.id: b for b in db.scalars(select(Brand).where(Brand.is_active.is_(True)))}
    processes = {p.id: p for p in db.scalars(select(Process).where(Process.is_active.is_(True)))}
    rules = list(
        db.scalars(select(OperatingRule).where(OperatingRule.is_active.is_(True)))
    )
    rules = [r for r in rules if r.brand_id in brands and r.process_id in processes]

    assignments = list(db.scalars(select(Assignment).where(Assignment.status == AssignmentStatus.ACTIVE)))
    holidays = list(
        db.scalars(
            select(Holiday)
            .where(Holiday.date >= month_dates[0], Holiday.date <= month_dates[-1])
            .options(joinedload(Holiday.brands))
        ).unique()
    )
    global_holidays, brand_holidays = get_applicable_holiday_dates(holidays)

    leaves = list(
        db.scalars(
            select(LeaveRequest).where(
                LeaveRequest.start_date <= month_dates[-1],
                LeaveRequest.end_date >= month_dates[0],
            )
        )
    )
    approved_leaves, _ = build_leave_maps(leaves, month_dates)
    comp_offs = list(db.scalars(select(CompOff)))
    used_comp_offs = build_comp_off_map(comp_offs, month_dates)
    avail_overrides = list(
        db.scalars(
            select(EmployeeAvailability).where(
                EmployeeAvailability.date >= month_dates[0],
                EmployeeAvailability.date <= month_dates[-1],
            )
        )
    )
    availability_map = build_availability_map(avail_overrides)

    # Index active assignments by (brand_id, process_id) and by employee_id
    assigns_by_bp: Dict[Tuple[int, int], List[Assignment]] = defaultdict(list)
    assigns_by_emp: Dict[int, List[Assignment]] = defaultdict(list)
    primary_emps_by_brand: Dict[int, Set[int]] = defaultdict(set)

    for a in assignments:
        if a.employee_id not in employees or a.brand_id not in brands or a.process_id not in processes:
            continue
        assigns_by_bp[(a.brand_id, a.process_id)].append(a)
        assigns_by_emp[a.employee_id].append(a)
        if a.responsibility_type == ResponsibilityType.PRIMARY:
            primary_emps_by_brand[a.brand_id].add(a.employee_id)

    # State trackers for greedy fairness & constraint enforcement
    emp_day_entries: Dict[Tuple[int, date], List[RosterEntry]] = defaultdict(list)
    emp_week_days: Dict[Tuple[int, Tuple[int, int]], Set[date]] = defaultdict(set)
    emp_total_days: Dict[int, int] = defaultdict(int)
    emp_weekend_days: Dict[int, int] = defaultdict(int)
    emp_total_slots: Dict[int, int] = defaultdict(int)

    # Pre-compute employee preferred/secondary weekly-off days
    def _pref_day(emp: Employee) -> int:
        if emp.weekly_off_rule:
            if emp.weekly_off_rule.fixed_day_off is not None:
                return emp.weekly_off_rule.fixed_day_off
            return emp.weekly_off_rule.preferred_day
        return emp.preferred_weekly_off

    def _secondary_off_day(emp: Employee) -> Optional[int]:
        if emp.weekly_off_rule:
            return emp.weekly_off_rule.secondary_day
        return emp.secondary_weekly_off

    # Determine each employee's non-operating holiday dates (only when NONE of their brands operate!)
    def _is_full_holiday_for_employee(emp_id: int, target_date: date) -> bool:
        emp_assigns = [a for a in assigns_by_emp.get(emp_id, []) if is_assignment_effective(a, target_date)]
        if not emp_assigns:
            return target_date in global_holidays
        any_holiday = False
        for a in emp_assigns:
            rule = next((r for r in rules if r.brand_id == a.brand_id and r.process_id == a.process_id), None)
            if rule is None:
                continue
            if is_rule_operating_on_date(rule, target_date, global_holidays, brand_holidays):
                return False
            if target_date in global_holidays or target_date in brand_holidays.get(a.brand_id, set()):
                any_holiday = True
        return any_holiday

    # Step 2 & 3: Build daily requirements sorted by date, then scarcity (tightest constraints first!)
    reqs_by_date: Dict[date, List[_Requirement]] = defaultdict(list)
    for rule in rules:
        brand = brands[rule.brand_id]
        proc = processes[rule.process_id]
        is_single = len(primary_emps_by_brand.get(brand.id, set())) == 1
        for target_date in month_dates:
            if not is_rule_operating_on_date(rule, target_date, global_holidays, brand_holidays):
                continue
            req_count = get_required_staffing_for_date(rule, target_date)
            eligible = []
            for a in assigns_by_bp.get((brand.id, proc.id), []):
                if not is_assignment_effective(a, target_date):
                    continue
                emp = employees[a.employee_id]
                if get_employee_block_reason(emp, target_date, approved_leaves, used_comp_offs, availability_map, a.shift.value) is None:
                    eligible.append(a.employee_id)
            eligible = sorted(set(eligible))
            reqs_by_date[target_date].append(
                _Requirement(
                    target_date=target_date,
                    rule=rule,
                    brand=brand,
                    process=proc,
                    required=req_count,
                    shift=rule.default_shift.value,
                    eligible_emp_ids=eligible,
                    is_single_resource=is_single,
                )
            )

    # Track employee-day "resting" decisions so single-resource specialists keep full days off
    generated_entries: List[RosterEntry] = []

    # Step 4, 5 & 6: Day-by-day deterministic constraint-aware greedy allocation
    for target_date in month_dates:
        week_key = target_date.isocalendar()[:2]
        day_reqs = reqs_by_date.get(target_date, [])
        # Sort tightest requirements first:
        # 1. fewest eligible employees
        # 2. single-resource brands first (protect dedicated accounts)
        # 3. highest required staffing
        # 4. deterministic brand & process codes
        day_reqs.sort(
            key=lambda r: (
                len(r.eligible_emp_ids),
                0 if r.is_single_resource else 1,
                -r.required,
                r.brand.code,
                r.process.code,
            )
        )

        # Keep track of who is already assigned to each slot on target_date
        slot_assigned: Dict[Tuple[int, int], Set[int]] = defaultdict(set)

        for req in day_reqs:
            needed = req.required
            assign_lookup: Dict[int, Assignment] = {}
            for a in assigns_by_bp.get((req.brand.id, req.process.id), []):
                if not is_assignment_effective(a, target_date):
                    continue
                # Prefer PRIMARY record over BACKUP if employee has both
                existing_a = assign_lookup.get(a.employee_id)
                if existing_a is None or (
                    existing_a.responsibility_type == ResponsibilityType.BACKUP
                    and a.responsibility_type == ResponsibilityType.PRIMARY
                ):
                    assign_lookup[a.employee_id] = a

            for _ in range(needed):
                candidate_scores: List[Tuple[tuple, int, str]] = []
                for emp_id in req.eligible_emp_ids:
                    if emp_id in slot_assigned[(req.brand.id, req.process.id)]:
                        continue
                    emp = employees[emp_id]
                    assignment = assign_lookup.get(emp_id)
                    if assignment is None:
                        continue
                    chosen_shift = assignment.shift.value
                    day_entries = emp_day_entries.get((emp_id, target_date), [])

                    # Mandatory checks
                    if len(day_entries) >= emp.max_assignments_per_day:
                        continue
                    if any(not shift_compatible(e.shift, chosen_shift) for e in day_entries):
                        continue

                    worked_week_set = emp_week_days.get((emp_id, week_key), set())
                    already_working_today = len(day_entries) > 0
                    if respect_max_weekly_days and (not already_working_today) and len(worked_week_set) >= emp.max_working_days_per_week:
                        continue

                    # Soft scoring (lower tuple = better candidate)
                    same_brand_today = any(e.brand_id == req.brand.id for e in day_entries)
                    pref_day = _pref_day(emp)
                    sec_day = _secondary_off_day(emp)

                    # Strongly prefer consolidating processes for the same employee on a day they already work
                    consolidation_penalty = 0 if same_brand_today else (1 if already_working_today else 2)

                    # Avoid working on preferred weekly-off day unless nobody else can cover!
                    if already_working_today:
                        pref_off_penalty = 0
                    elif target_date.weekday() == pref_day:
                        pref_off_penalty = 2
                    elif sec_day is not None and target_date.weekday() == sec_day:
                        pref_off_penalty = 1
                    else:
                        pref_off_penalty = 0

                    # Prefer PRIMARY over BACKUP when both are available and neither is overloaded
                    backup_penalty = 0 if assignment.responsibility_type == ResponsibilityType.PRIMARY else 1

                    # Check weekend fairness
                    weekend_penalty = emp_weekend_days[emp_id] if target_date.weekday() in (5, 6) else 0

                    # Overall workload fairness
                    week_days_count = len(worked_week_set)
                    total_days_count = emp_total_days[emp_id]
                    total_slots_count = emp_total_slots[emp_id]

                    score_key = (
                        pref_off_penalty,       # Mandatory coverage beats preferred off, so preferred off goes last
                        consolidation_penalty,  # Keep single-resource employees cohesive on one day
                        backup_penalty,         # Prefer primary before pulling in backups
                        week_days_count,        # Fair weekly workload
                        weekend_penalty,        # Fair weekend distribution
                        total_days_count,       # Fair monthly working days
                        total_slots_count,      # Tie-break on total slots
                        emp.employee_code,      # 100% deterministic final tie-breaker
                    )
                    candidate_scores.append((score_key, emp_id, chosen_shift))

                if not candidate_scores:
                    break

                candidate_scores.sort(key=lambda item: item[0])
                _, chosen_emp_id, chosen_shift = candidate_scores[0]
                chosen_emp = employees[chosen_emp_id]
                assignment = assign_lookup[chosen_emp_id]

                note_parts = []
                if assignment.responsibility_type == ResponsibilityType.BACKUP:
                    note_parts.append("Allocated via backup assignment")
                if target_date.weekday() == _pref_day(chosen_emp):
                    note_parts.append("Scheduled on preferred weekly-off to maintain mandatory coverage")

                entry = RosterEntry(
                    roster_id=roster.id,
                    date=target_date,
                    employee_id=chosen_emp_id,
                    brand_id=req.brand.id,
                    process_id=req.process.id,
                    shift=chosen_shift,
                    entry_status=RosterEntryStatus.WORKING,
                    source=RosterEntrySource.GENERATED,
                    notes="; ".join(note_parts) if note_parts else None,
                )
                generated_entries.append(entry)
                slot_assigned[(req.brand.id, req.process.id)].add(chosen_emp_id)
                emp_day_entries[(chosen_emp_id, target_date)].append(entry)
                if target_date not in emp_week_days[(chosen_emp_id, week_key)]:
                    emp_week_days[(chosen_emp_id, week_key)].add(target_date)
                    emp_total_days[chosen_emp_id] += 1
                    if target_date.weekday() in (5, 6):
                        emp_weekend_days[chosen_emp_id] += 1
                emp_total_slots[chosen_emp_id] += 1

        # Step 7: Create explicit non-working status entries for every active employee not working today
        for emp_id, emp in sorted(employees.items(), key=lambda kv: kv[1].employee_code):
            if emp_day_entries.get((emp_id, target_date)):
                continue
            block = get_employee_block_reason(emp, target_date, approved_leaves, used_comp_offs, availability_map)
            if block is not None:
                status_str, reason = block
                entry_status = RosterEntryStatus(status_str)
                note = reason
            elif _is_full_holiday_for_employee(emp_id, target_date):
                entry_status = RosterEntryStatus.HOLIDAY
                note = "Applicable public holiday (all assigned processes closed)"
            else:
                entry_status = RosterEntryStatus.WEEKLY_OFF
                note = (
                    "Preferred weekly off"
                    if target_date.weekday() == _pref_day(emp)
                    else "Scheduled weekly off"
                )

            generated_entries.append(
                RosterEntry(
                    roster_id=roster.id,
                    date=target_date,
                    employee_id=emp_id,
                    brand_id=None,
                    process_id=None,
                    shift="OFF",
                    entry_status=entry_status,
                    source=RosterEntrySource.GENERATED,
                    notes=note,
                )
            )

    db.add_all(generated_entries)
    db.flush()

    db.add(
        RosterChangeLog(
            roster_id=roster.id,
            actor_id=generated_by_id,
            action="GENERATE_ROSTER",
            summary=f"Generated monthly roster '{roster_name}' with {len(generated_entries)} entries.",
            new_value={"month": month, "year": year, "version": next_version, "entries_count": len(generated_entries)},
        )
    )

    # Step 8 & 9: Complete validation & conflict detection pass
    validate_roster(db, roster.id)
    db.commit()
    db.refresh(roster)
    return roster


def regenerate_affected_dates(
    db: Session,
    roster_id: int,
    dates: List[date],
    employee_id: Optional[int] = None,
    brand_ids: Optional[List[int]] = None,
    apply_changes: bool = True,
    auto_assign_backup: bool = True,
    actor_id: Optional[int] = None,
    reason: Optional[str] = None,
) -> dict:
    """Revalidate and optionally repair ONLY the affected dates without rebuilding the whole month.

    Handles both single-resource brand unavailability (reports all uncovered processes
    + backup recommendations) and multi-resource brands (checks if remaining employees
    can maintain minimum coverage).
    """
    roster = db.get(Roster, roster_id)
    if roster is None:
        raise ValueError(f"Roster {roster_id} not found")

    target_dates = sorted({d for d in dates if d.year == roster.year and d.month == roster.month})
    if not target_dates:
        raise ValueError("None of the specified dates belong to this roster's month/year")

    coverage_before = roster.coverage_percentage
    mandatory_before = roster.mandatory_conflict_count
    month_dates = get_month_dates(roster.year, roster.month)

    rules = list(
        db.scalars(
            select(OperatingRule)
            .where(OperatingRule.is_active.is_(True))
            .options(joinedload(OperatingRule.brand), joinedload(OperatingRule.process))
        )
    )
    if brand_ids:
        brand_filter = set(brand_ids)
        rules = [r for r in rules if r.brand_id in brand_filter]

    holidays = list(
        db.scalars(
            select(Holiday)
            .where(Holiday.date >= month_dates[0], Holiday.date <= month_dates[-1])
            .options(joinedload(Holiday.brands))
        ).unique()
    )
    global_holidays, brand_holidays = get_applicable_holiday_dates(holidays)

    leaves = list(
        db.scalars(
            select(LeaveRequest).where(
                LeaveRequest.start_date <= month_dates[-1],
                LeaveRequest.end_date >= month_dates[0],
            )
        )
    )
    approved_leaves, _ = build_leave_maps(leaves, month_dates)
    comp_offs = list(db.scalars(select(CompOff)))
    used_comp_offs = build_comp_off_map(comp_offs, month_dates)
    avail_overrides = list(
        db.scalars(
            select(EmployeeAvailability).where(
                EmployeeAvailability.date >= month_dates[0],
                EmployeeAvailability.date <= month_dates[-1],
            )
        )
    )
    availability_map = build_availability_map(avail_overrides)
    employees = {e.id: e for e in db.scalars(select(Employee))}

    # Collect entries on target dates
    entries_on_dates = list(
        db.scalars(
            select(RosterEntry).where(
                RosterEntry.roster_id == roster_id,
                RosterEntry.date.in_(target_dates),
            )
        )
    )

    # Identify brand-processes affected (if employee_id provided, find all slots they were working or assigned to)
    affected_slots: Set[Tuple[date, int, int]] = set()
    invalidated_entries: List[RosterEntry] = []

    for entry in entries_on_dates:
        if entry.entry_status != RosterEntryStatus.WORKING:
            continue
        emp = employees.get(entry.employee_id)
        if emp is None:
            continue
        block = get_employee_block_reason(emp, entry.date, approved_leaves, used_comp_offs, availability_map, entry.shift)
        is_target_emp = employee_id is not None and entry.employee_id == employee_id
        if block is not None or (is_target_emp and block is not None):
            invalidated_entries.append(entry)
            if entry.brand_id and entry.process_id:
                affected_slots.add((entry.date, entry.brand_id, entry.process_id))
        elif is_target_emp and entry.brand_id and entry.process_id:
            affected_slots.add((entry.date, entry.brand_id, entry.process_id))

    # Also include rules where target_date operates and brand_ids explicitly selected
    if brand_ids or not affected_slots:
        for rule in rules:
            for d in target_dates:
                if is_rule_operating_on_date(rule, d, global_holidays, brand_holidays):
                    affected_slots.add((d, rule.brand_id, rule.process_id))

    if apply_changes and invalidated_entries:
        replaced_emp_dates: Set[Tuple[int, date]] = set()
        for entry in invalidated_entries:
            emp = employees[entry.employee_id]
            block = get_employee_block_reason(emp, entry.date, approved_leaves, used_comp_offs, availability_map, entry.shift)
            status_str, block_reason = block if block else ("UNAVAILABLE", reason or "Marked unavailable")
            key = (entry.employee_id, entry.date)
            db.delete(entry)
            if key not in replaced_emp_dates:
                db.add(
                    RosterEntry(
                        roster_id=roster_id,
                        date=entry.date,
                        employee_id=entry.employee_id,
                        brand_id=None,
                        process_id=None,
                        shift="OFF",
                        entry_status=RosterEntryStatus(status_str),
                        source=RosterEntrySource.PARTIAL_REGEN,
                        notes=block_reason,
                    )
                )
                replaced_emp_dates.add(key)
        db.flush()

    impacts = []
    rule_lookup = {(r.brand_id, r.process_id): r for r in rules}
    for target_date, brand_id, process_id in sorted(affected_slots):
        rule = rule_lookup.get((brand_id, process_id))
        if rule is None or not is_rule_operating_on_date(rule, target_date, global_holidays, brand_holidays):
            continue

        req = get_required_staffing_for_date(rule, target_date)
        current_working = list(
            db.scalars(
                select(RosterEntry).where(
                    RosterEntry.roster_id == roster_id,
                    RosterEntry.date == target_date,
                    RosterEntry.brand_id == brand_id,
                    RosterEntry.process_id == process_id,
                    RosterEntry.entry_status == RosterEntryStatus.WORKING,
                )
            )
        )
        # During dry-run preview (apply_changes=False), simulate the target employee as unavailable
        # even if an EmployeeAvailability override has not been persisted yet.
        simulated_excluded = employee_id if (not apply_changes and employee_id is not None) else None
        valid_working = [
            e
            for e in current_working
            if e.employee_id in employees
            and e.employee_id != simulated_excluded
            and get_employee_block_reason(employees[e.employee_id], target_date, approved_leaves, used_comp_offs, availability_map, e.shift) is None
        ]
        covered_before = len(current_working)
        covered_after = len(valid_working)
        gap = max(0, req - covered_after)

        exclude_ids = {employee_id} if employee_id else set()
        backups = recommend_backups(
            db=db,
            roster_id=roster_id,
            target_date=target_date,
            brand_id=brand_id,
            process_id=process_id,
            required_shift=rule.default_shift.value,
            exclude_employee_ids=exclude_ids,
            limit=5,
        )

        assigned_backup_name = None
        note = ""
        if gap == 0:
            note = f"Coverage maintained ({covered_after}/{req}) by remaining assigned team."
        else:
            if apply_changes and auto_assign_backup and backups:
                # Assign top-ranked eligible backup(s) up to gap
                assigned_names = []
                for cand in backups[:gap]:
                    # Remove any existing off entry on that date for this backup employee
                    existing_offs = list(
                        db.scalars(
                            select(RosterEntry).where(
                                RosterEntry.roster_id == roster_id,
                                RosterEntry.date == target_date,
                                RosterEntry.employee_id == cand.employee_id,
                                RosterEntry.entry_status != RosterEntryStatus.WORKING,
                            )
                        )
                    )
                    for off_e in existing_offs:
                        db.delete(off_e)
                    db.add(
                        RosterEntry(
                            roster_id=roster_id,
                            date=target_date,
                            employee_id=cand.employee_id,
                            brand_id=brand_id,
                            process_id=process_id,
                            shift=rule.default_shift.value,
                            entry_status=RosterEntryStatus.WORKING,
                            source=RosterEntrySource.PARTIAL_REGEN,
                            notes=f"Auto-assigned backup during partial regeneration ({cand.match_reason})",
                        )
                    )
                    assigned_names.append(f"{cand.employee_name} ({cand.employee_code})")
                    covered_after += 1
                    gap = max(0, req - covered_after)
                db.flush()
                assigned_backup_name = ", ".join(assigned_names)
                note = f"Assigned backup(s): {assigned_backup_name}."
                if gap > 0:
                    note += f" Remaining gap: {gap}."
            elif backups:
                note = f"Gap of {gap} slot(s). Top recommendation: {backups[0].employee_name} ({backups[0].match_reason})."
            else:
                note = f"Unresolved gap of {gap} slot(s): no eligible backup available with remaining capacity."

        impacts.append(
            {
                "date": target_date,
                "brand_id": brand_id,
                "brand_name": rule.brand.name,
                "process_id": process_id,
                "process_name": rule.process.name,
                "required_staffing": req,
                "covered_before": covered_before,
                "covered_after": covered_after,
                "gap": gap,
                "assigned_backup": assigned_backup_name,
                "recommended_backups": backups,
                "note": note,
            }
        )

    if apply_changes:
        validate_roster(
            db=db,
            roster_id=roster_id,
            availability_triggered_dates=set(target_dates),
            availability_triggered_employee_id=employee_id,
        )
        db.add(
            RosterChangeLog(
                roster_id=roster_id,
                actor_id=actor_id,
                action="PARTIAL_REGENERATE",
                entry_date=target_dates[0],
                employee_id=employee_id,
                summary=(
                    f"Revalidated {len(target_dates)} affected date(s); "
                    f"invalidated {len(invalidated_entries)} entry(ies); "
                    f"coverage {coverage_before}% -> {roster.coverage_percentage}%."
                    + (f" Reason: {reason}" if reason else "")
                ),
                previous_value={"coverage": coverage_before, "mandatory_conflicts": mandatory_before},
                new_value={"coverage": roster.coverage_percentage, "mandatory_conflicts": roster.mandatory_conflict_count},
            )
        )
        db.commit()
        db.refresh(roster)

    total_remaining_gaps = sum(item["gap"] for item in impacts)
    if apply_changes:
        coverage_after = roster.coverage_percentage
        mandatory_after = roster.mandatory_conflict_count
    else:
        projected_gap_delta = sum(
            max(0, min(item["required_staffing"], item["covered_before"]) - min(item["required_staffing"], item["covered_after"]))
            for item in impacts
        )
        new_gap_slots = sum(
            1
            for item in impacts
            if item["gap"] > 0 and item["covered_before"] >= item["required_staffing"]
        )
        if roster.total_required_slots > 0:
            projected_covered = max(0, roster.total_covered_slots - projected_gap_delta)
            coverage_after = round((projected_covered / roster.total_required_slots) * 100.0, 2)
        else:
            coverage_after = coverage_before
        mandatory_after = mandatory_before + new_gap_slots

    summary = (
        f"Processed {len(target_dates)} date(s) across {len(impacts)} brand-process slot(s). "
        f"{'Applied changes. ' if apply_changes else 'Dry-run preview only. '}"
        f"Remaining uncovered slots on affected dates: {total_remaining_gaps}."
    )
    return {
        "roster_id": roster_id,
        "dates_processed": target_dates,
        "applied": apply_changes,
        "coverage_before": coverage_before,
        "coverage_after": coverage_after,
        "mandatory_conflicts_before": mandatory_before,
        "mandatory_conflicts_after": mandatory_after,
        "impacts": impacts,
        "summary": summary,
    }
