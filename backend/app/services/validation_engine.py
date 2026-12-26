"""Coverage validation, conflict detection, and backup recommendation engine.

Differentiates mandatory constraint violations (which block roster publication)
from soft preference warnings and pending-leave risk notices.
"""

from collections import defaultdict
from datetime import date, datetime, timezone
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
    Pod,
    Process,
    ResponsibilityType,
)
from app.models.roster import (
    ConflictResolutionStatus,
    ConflictSeverity,
    ConflictType,
    Roster,
    RosterEntry,
    RosterEntryStatus,
    RosterStatus,
    SchedulingConflict,
)
from app.schemas.roster import BackupRecommendation
from app.services.calendar_utils import (
    WEEKDAY_NAMES,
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


def recommend_backups(
    db: Session,
    roster_id: int,
    target_date: date,
    brand_id: int,
    process_id: int,
    required_shift: str = "GENERAL",
    exclude_employee_ids: Optional[Set[int]] = None,
    limit: int = 5,
) -> List[BackupRecommendation]:
    """Rank eligible backup employees for an uncovered (date, brand, process) slot.

    Priority order:
    1. Existing BACKUP assignment on the same (brand, process)
    2. Existing PRIMARY assignment on the same (brand, process) not yet working that slot
    3. Existing assignment on the same brand (different process) with skill match
    4. Skilled employee in the same pod with remaining daily/weekly capacity
    5. Any skilled active employee across other pods with remaining capacity
    """
    exclude_ids = set(exclude_employee_ids or set())
    month_dates = get_month_dates(target_date.year, target_date.month)
    week_key = target_date.isocalendar()[:2]

    employees = list(
        db.scalars(
            select(Employee)
            .where(Employee.is_active.is_(True))
            .options(joinedload(Employee.pod), joinedload(Employee.process_skills))
            .order_by(Employee.employee_code)
        ).unique()
    )
    brand_assignments = list(
        db.scalars(
            select(Assignment).where(
                Assignment.status == AssignmentStatus.ACTIVE,
                Assignment.brand_id == brand_id,
            )
        )
    )
    target_brand_pods: Set[int] = set()
    emp_brand_assign: Dict[int, List[Assignment]] = defaultdict(list)
    for a in brand_assignments:
        if is_assignment_effective(a, target_date):
            emp_brand_assign[a.employee_id].append(a)
            for emp in employees:
                if emp.id == a.employee_id and emp.pod_id:
                    target_brand_pods.add(emp.pod_id)

    leaves = list(
        db.scalars(
            select(LeaveRequest).where(
                LeaveRequest.start_date <= month_dates[-1],
                LeaveRequest.end_date >= month_dates[0],
            )
        )
    )
    comp_offs = list(db.scalars(select(CompOff)))
    avail_overrides = list(
        db.scalars(
            select(EmployeeAvailability).where(
                EmployeeAvailability.date >= month_dates[0],
                EmployeeAvailability.date <= month_dates[-1],
            )
        )
    )
    approved_leaves, _ = build_leave_maps(leaves, month_dates)
    used_comp_offs = build_comp_off_map(comp_offs, month_dates)
    availability_map = build_availability_map(avail_overrides)

    entries = list(
        db.scalars(
            select(RosterEntry).where(
                RosterEntry.roster_id == roster_id,
                RosterEntry.entry_status == RosterEntryStatus.WORKING,
            )
        )
    )
    already_covering_this_slot: Set[int] = set()
    entries_on_date: Dict[int, List[RosterEntry]] = defaultdict(list)
    weekly_days: Dict[int, Set[date]] = defaultdict(set)

    for entry in entries:
        if entry.date.isocalendar()[:2] == week_key:
            weekly_days[entry.employee_id].add(entry.date)
        if entry.date == target_date:
            entries_on_date[entry.employee_id].append(entry)
            if entry.brand_id == brand_id and entry.process_id == process_id:
                already_covering_this_slot.add(entry.employee_id)

    candidates: List[BackupRecommendation] = []
    for emp in employees:
        if emp.id in exclude_ids or emp.id in already_covering_this_slot:
            continue
        if get_employee_block_reason(emp, target_date, approved_leaves, used_comp_offs, availability_map, required_shift):
            continue

        day_entries = entries_on_date.get(emp.id, [])
        if any(not shift_compatible(e.shift, required_shift) for e in day_entries):
            continue

        worked_week = len(weekly_days.get(emp.id, set()))
        already_working_today = len(day_entries) > 0
        if not already_working_today and worked_week >= emp.max_working_days_per_week:
            continue
        if len(day_entries) >= emp.max_assignments_per_day:
            continue

        emp_ba = emp_brand_assign.get(emp.id, [])
        has_exact_backup = any(
            a.process_id == process_id and a.responsibility_type == ResponsibilityType.BACKUP for a in emp_ba
        )
        has_exact_primary = any(
            a.process_id == process_id and a.responsibility_type == ResponsibilityType.PRIMARY for a in emp_ba
        )
        has_same_brand = len(emp_ba) > 0
        has_skill = any(s.process_id == process_id for s in emp.process_skills)
        same_pod = emp.pod_id in target_brand_pods if emp.pod_id else False

        if not (has_exact_backup or has_exact_primary or has_same_brand or has_skill):
            continue

        score = 0.0
        reasons: List[str] = []
        if has_exact_backup:
            score += 100.0
            reasons.append("Designated backup for this brand & process")
        elif has_exact_primary:
            score += 90.0
            reasons.append("Assigned primary specialist currently free on slot")
        elif has_same_brand and has_skill:
            score += 75.0
            reasons.append("Works same brand & trained in process")
        elif has_skill and same_pod:
            score += 60.0
            reasons.append("Same pod & process-skilled cross-brand backup")
        elif has_skill:
            score += 45.0
            reasons.append("Cross-pod employee with matching process skill")
        elif has_same_brand:
            score += 35.0
            reasons.append("Familiar with brand (needs process training check)")

        # Penalize higher daily and weekly workload deterministically
        score -= len(day_entries) * 8.0
        score -= worked_week * 2.5
        if emp.preferred_weekly_off == target_date.weekday():
            score -= 10.0
            reasons.append("Note: preferred weekly-off day")

        candidates.append(
            BackupRecommendation(
                employee_id=emp.id,
                employee_code=emp.employee_code,
                employee_name=emp.full_name,
                pod_name=emp.pod.name if emp.pod else None,
                match_reason="; ".join(reasons),
                current_assignments_on_date=len(day_entries),
                weekly_days_worked=worked_week,
                max_working_days_per_week=emp.max_working_days_per_week,
                is_already_assigned_to_brand=has_same_brand,
                is_backup_assignment=has_exact_backup,
                score=round(score, 2),
            )
        )

    candidates.sort(key=lambda c: (-c.score, c.current_assignments_on_date, c.weekly_days_worked, c.employee_code))
    return candidates[:limit]


def compute_roster_coverage(
    db: Session,
    roster: Roster,
) -> dict:
    """Calculate accurate company, pod, brand, process, and daily coverage statistics."""
    month_dates = get_month_dates(roster.year, roster.month)
    rules = list(
        db.scalars(
            select(OperatingRule)
            .where(OperatingRule.is_active.is_(True))
            .options(joinedload(OperatingRule.brand), joinedload(OperatingRule.process))
        )
    )
    rules = [r for r in rules if r.brand.is_active and r.process.is_active]

    holidays = list(
        db.scalars(
            select(Holiday)
            .where(Holiday.date >= month_dates[0], Holiday.date <= month_dates[-1])
            .options(joinedload(Holiday.brands))
        ).unique()
    )
    global_holidays, brand_holidays = get_applicable_holiday_dates(holidays)

    entries = list(
        db.scalars(
            select(RosterEntry).where(
                RosterEntry.roster_id == roster.id,
                RosterEntry.entry_status == RosterEntryStatus.WORKING,
            )
        )
    )
    employees = {e.id: e for e in db.scalars(select(Employee))}
    pods = {p.id: p for p in db.scalars(select(Pod))}
    brands = {b.id: b for b in db.scalars(select(Brand))}
    processes = {p.id: p for p in db.scalars(select(Process))}
    assignments = list(db.scalars(select(Assignment).where(Assignment.status == AssignmentStatus.ACTIVE)))

    # Map (brand_id, process_id) -> primary pod id for pod coverage aggregation
    brand_proc_pods: Dict[Tuple[int, int], Set[int]] = defaultdict(set)
    for a in assignments:
        emp = employees.get(a.employee_id)
        if emp and emp.pod_id:
            brand_proc_pods[(a.brand_id, a.process_id)].add(emp.pod_id)

    slot_employees: Dict[Tuple[date, int, int], Set[int]] = defaultdict(set)
    for entry in entries:
        if entry.brand_id and entry.process_id:
            slot_employees[(entry.date, entry.brand_id, entry.process_id)].add(entry.employee_id)

    total_required = 0
    total_covered = 0

    brand_stats: Dict[int, dict] = {}
    process_stats: Dict[int, dict] = {}
    pod_stats: Dict[int, dict] = {}
    daily_stats: Dict[date, dict] = {
        d: {"date": d.isoformat(), "required": 0, "covered": 0, "gap": 0, "coverage_percentage": 100.0}
        for d in month_dates
    }

    for rule in rules:
        b = brands.get(rule.brand_id)
        p = processes.get(rule.process_id)
        if not b or not p:
            continue

        b_entry = brand_stats.setdefault(
            b.id,
            {"id": b.id, "code": b.code, "name": b.name, "required": 0, "covered": 0, "gap_days": set()},
        )
        p_entry = process_stats.setdefault(
            p.id,
            {"id": p.id, "code": p.code, "name": p.name, "required": 0, "covered": 0, "gap_days": set()},
        )
        target_pods = brand_proc_pods.get((b.id, p.id), set())

        for target_date in month_dates:
            if not is_rule_operating_on_date(rule, target_date, global_holidays, brand_holidays):
                continue

            req = get_required_staffing_for_date(rule, target_date)
            actual = len(slot_employees.get((target_date, b.id, p.id), set()))
            capped_covered = min(req, actual)
            gap = max(0, req - actual)

            total_required += req
            total_covered += capped_covered

            b_entry["required"] += req
            b_entry["covered"] += capped_covered
            if gap > 0:
                b_entry["gap_days"].add(target_date)

            p_entry["required"] += req
            p_entry["covered"] += capped_covered
            if gap > 0:
                p_entry["gap_days"].add(target_date)

            daily_stats[target_date]["required"] += req
            daily_stats[target_date]["covered"] += capped_covered
            daily_stats[target_date]["gap"] += gap

            for pod_id in target_pods:
                pod_obj = pods.get(pod_id)
                if not pod_obj:
                    continue
                pod_entry = pod_stats.setdefault(
                    pod_id,
                    {"id": pod_obj.id, "code": pod_obj.code, "name": pod_obj.name, "required": 0, "covered": 0, "gap_days": set()},
                )
                pod_entry["required"] += req
                pod_entry["covered"] += capped_covered
                if gap > 0:
                    pod_entry["gap_days"].add(target_date)

    def _finalize(stats_map: Dict[int, dict]) -> List[dict]:
        output = []
        for item in sorted(stats_map.values(), key=lambda x: x["code"]):
            req = item["required"]
            cov = item["covered"]
            pct = round((cov / req) * 100.0, 2) if req > 0 else 100.0
            output.append(
                {
                    "id": item["id"],
                    "code": item["code"],
                    "name": item["name"],
                    "required_slots": req,
                    "covered_slots": cov,
                    "gap_slots": max(0, req - cov),
                    "coverage_percentage": pct,
                    "gap_days_count": len(item["gap_days"]),
                }
            )
        return output

    daily_list = []
    for d in month_dates:
        row = daily_stats[d]
        req = row["required"]
        row["coverage_percentage"] = round((row["covered"] / req) * 100.0, 2) if req > 0 else 100.0
        daily_list.append(row)

    total_pct = round((total_covered / total_required) * 100.0, 2) if total_required > 0 else 100.0
    return {
        "roster_id": roster.id,
        "month": roster.month,
        "year": roster.year,
        "total_required_slots": total_required,
        "total_covered_slots": total_covered,
        "total_gap_slots": max(0, total_required - total_covered),
        "coverage_percentage": total_pct,
        "daily_coverage": daily_list,
        "by_pod": _finalize(pod_stats),
        "by_brand": _finalize(brand_stats),
        "by_process": _finalize(process_stats),
    }


def validate_roster(
    db: Session,
    roster_id: int,
    preserve_resolved: bool = False,
    availability_triggered_dates: Optional[Set[date]] = None,
    availability_triggered_employee_id: Optional[int] = None,
) -> dict:
    """Run a full conflict-detection and coverage-validation pass over a roster.

    Rebuilds SchedulingConflict records deterministically and updates roster summary
    metrics. If mandatory conflicts exist and the roster was VALIDATED/PUBLISHED,
    downgrades VALIDATED rosters back to DRAFT (preventing silent invalid schedules).
    """
    roster = db.get(Roster, roster_id)
    if roster is None:
        raise ValueError(f"Roster {roster_id} not found")

    month_dates = get_month_dates(roster.year, roster.month)
    availability_triggered_dates = availability_triggered_dates or set()

    employees = {
        e.id: e
        for e in db.scalars(
            select(Employee).options(joinedload(Employee.process_skills), joinedload(Employee.weekly_off_rule))
        ).unique()
    }
    brands = {b.id: b for b in db.scalars(select(Brand))}
    processes = {p.id: p for p in db.scalars(select(Process))}

    rules = list(
        db.scalars(
            select(OperatingRule)
            .where(OperatingRule.is_active.is_(True))
            .options(joinedload(OperatingRule.brand), joinedload(OperatingRule.process))
        )
    )
    rule_map: Dict[Tuple[int, int], OperatingRule] = {(r.brand_id, r.process_id): r for r in rules}

    assignments = list(db.scalars(select(Assignment)))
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
    approved_leaves, pending_leaves = build_leave_maps(leaves, month_dates)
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

    entries = list(db.scalars(select(RosterEntry).where(RosterEntry.roster_id == roster_id)))

    # Preserve manually acknowledged/resolved statuses if requested
    existing_status: Dict[tuple, tuple] = {}
    if preserve_resolved:
        for c in db.scalars(select(SchedulingConflict).where(SchedulingConflict.roster_id == roster_id)):
            if c.resolution_status != ConflictResolutionStatus.OPEN:
                key = (c.date, c.brand_id, c.process_id, c.employee_id, c.conflict_type)
                existing_status[key] = (c.resolution_status, c.resolution_notes, c.resolved_by_id, c.resolved_at)

    # Clear old conflicts for fresh deterministic validation
    for old_conflict in db.scalars(select(SchedulingConflict).where(SchedulingConflict.roster_id == roster_id)):
        db.delete(old_conflict)
    db.flush()

    new_conflicts: List[SchedulingConflict] = []

    def _add_conflict(
        target_date: date,
        conflict_type: ConflictType,
        severity: ConflictSeverity,
        is_mandatory: bool,
        description: str,
        suggested_resolution: str,
        brand_id: Optional[int] = None,
        process_id: Optional[int] = None,
        employee_id: Optional[int] = None,
    ) -> None:
        key = (target_date, brand_id, process_id, employee_id, conflict_type)
        prev = existing_status.get(key)
        res_status = prev[0] if prev else ConflictResolutionStatus.OPEN
        res_notes = prev[1] if prev else None
        res_by = prev[2] if prev else None
        res_at = prev[3] if prev else None

        conflict = SchedulingConflict(
            roster_id=roster_id,
            date=target_date,
            brand_id=brand_id,
            process_id=process_id,
            employee_id=employee_id,
            conflict_type=conflict_type,
            severity=severity,
            is_mandatory=is_mandatory,
            description=description,
            suggested_resolution=suggested_resolution,
            resolution_status=res_status,
            resolution_notes=res_notes,
            resolved_by_id=res_by,
            resolved_at=res_at,
        )
        new_conflicts.append(conflict)

    # Index entries for fast validation
    working_by_slot: Dict[Tuple[date, int, int], List[RosterEntry]] = defaultdict(list)
    working_by_emp_date: Dict[Tuple[int, date], List[RosterEntry]] = defaultdict(list)
    off_by_emp_date: Dict[Tuple[int, date], List[RosterEntry]] = defaultdict(list)
    working_days_by_emp_week: Dict[Tuple[int, Tuple[int, int]], Set[date]] = defaultdict(set)
    seen_slot_keys: Set[Tuple[date, int, Optional[int], Optional[int]]] = set()
    emp_skill_ids: Dict[int, Set[int]] = {
        eid: {sk.process_id for sk in emp.process_skills} for eid, emp in employees.items()
    }

    for entry in entries:
        if entry.entry_status == RosterEntryStatus.WORKING:
            working_by_emp_date[(entry.employee_id, entry.date)].append(entry)
            working_days_by_emp_week[(entry.employee_id, entry.date.isocalendar()[:2])].add(entry.date)
            if entry.brand_id and entry.process_id:
                working_by_slot[(entry.date, entry.brand_id, entry.process_id)].append(entry)
            dup_key = (entry.date, entry.employee_id, entry.brand_id, entry.process_id)
            if dup_key in seen_slot_keys:
                emp = employees.get(entry.employee_id)
                _add_conflict(
                    target_date=entry.date,
                    conflict_type=ConflictType.DUPLICATE_ENTRY,
                    severity=ConflictSeverity.HIGH,
                    is_mandatory=True,
                    description=f"Duplicate working assignment detected for {emp.full_name if emp else entry.employee_id} on {entry.date.isoformat()}.",
                    suggested_resolution="Remove the duplicate roster entry.",
                    brand_id=entry.brand_id,
                    process_id=entry.process_id,
                    employee_id=entry.employee_id,
                )
            seen_slot_keys.add(dup_key)
        else:
            off_by_emp_date[(entry.employee_id, entry.date)].append(entry)

    # 1. Employee-level entry validation
    for (emp_id, target_date), emp_entries in sorted(working_by_emp_date.items()):
        emp = employees.get(emp_id)
        if emp is None:
            continue

        # Check conflict with non-working status entry on same day
        day_offs = off_by_emp_date.get((emp_id, target_date), [])
        if any(e.entry_status == RosterEntryStatus.WEEKLY_OFF for e in day_offs):
            _add_conflict(
                target_date=target_date,
                conflict_type=ConflictType.ASSIGNED_ON_WEEKLY_OFF,
                severity=ConflictSeverity.HIGH,
                is_mandatory=True,
                description=f"{emp.full_name} is marked both WORKING and WEEKLY_OFF on {target_date.isoformat()}.",
                suggested_resolution="Remove either the working shift or the weekly-off entry.",
                employee_id=emp.id,
            )

        # Check approved leave / comp-off / unavailability
        block = get_employee_block_reason(emp, target_date, approved_leaves, used_comp_offs, availability_map)
        if block is not None:
            b_status, b_reason = block
            if b_status in ("LEAVE", "COMP_OFF"):
                _add_conflict(
                    target_date=target_date,
                    conflict_type=ConflictType.ASSIGNED_ON_LEAVE,
                    severity=ConflictSeverity.CRITICAL,
                    is_mandatory=True,
                    description=f"{emp.full_name} is scheduled WORKING on {target_date.isoformat()} despite {b_reason}.",
                    suggested_resolution="Unassign employee and allocate an eligible backup specialist.",
                    brand_id=emp_entries[0].brand_id,
                    process_id=emp_entries[0].process_id,
                    employee_id=emp.id,
                )
            else:
                _add_conflict(
                    target_date=target_date,
                    conflict_type=ConflictType.ASSIGNED_WHEN_UNAVAILABLE,
                    severity=ConflictSeverity.CRITICAL,
                    is_mandatory=True,
                    description=f"{emp.full_name} is scheduled WORKING on {target_date.isoformat()} despite being unavailable ({b_reason}).",
                    suggested_resolution="Replace with an eligible backup employee or update availability status.",
                    brand_id=emp_entries[0].brand_id,
                    process_id=emp_entries[0].process_id,
                    employee_id=emp.id,
                )

        # Check pending leave warning (non-mandatory!)
        pending = pending_leaves.get((emp_id, target_date))
        if pending is not None and block is None:
            _add_conflict(
                target_date=target_date,
                conflict_type=ConflictType.PENDING_LEAVE_RISK,
                severity=ConflictSeverity.LOW,
                is_mandatory=False,
                description=f"{emp.full_name} has a PENDING {pending.leave_type.value} leave request on {target_date.isoformat()}.",
                suggested_resolution="Plan a backup employee before approving this leave request.",
                brand_id=emp_entries[0].brand_id,
                process_id=emp_entries[0].process_id,
                employee_id=emp.id,
            )

        # Check preferred weekly-off violation (soft preference warning!)
        pref_day = emp.weekly_off_rule.preferred_day if emp.weekly_off_rule else emp.preferred_weekly_off
        if target_date.weekday() == pref_day and block is None:
            _add_conflict(
                target_date=target_date,
                conflict_type=ConflictType.PREFERENCE_VIOLATION,
                severity=ConflictSeverity.LOW,
                is_mandatory=False,
                description=f"{emp.full_name} is scheduled on their preferred weekly-off day ({WEEKDAY_NAMES[pref_day]}) on {target_date.isoformat()}.",
                suggested_resolution="Assign a backup resource if you want to honor the employee's preferred day off.",
                brand_id=emp_entries[0].brand_id,
                process_id=emp_entries[0].process_id,
                employee_id=emp.id,
            )

        # Check incompatible overlapping shifts
        for i in range(len(emp_entries)):
            for j in range(i + 1, len(emp_entries)):
                if not shift_compatible(emp_entries[i].shift, emp_entries[j].shift):
                    _add_conflict(
                        target_date=target_date,
                        conflict_type=ConflictType.OVERLAPPING_INCOMPATIBLE_SHIFTS,
                        severity=ConflictSeverity.CRITICAL,
                        is_mandatory=True,
                        description=(
                            f"{emp.full_name} has incompatible shifts ({emp_entries[i].shift} and "
                            f"{emp_entries[j].shift}) on {target_date.isoformat()}."
                        ),
                        suggested_resolution="Align both assignments to compatible shifts or reassign one process.",
                        brand_id=emp_entries[j].brand_id,
                        process_id=emp_entries[j].process_id,
                        employee_id=emp.id,
                    )

        # Check max daily assignments
        if len(emp_entries) > emp.max_assignments_per_day:
            _add_conflict(
                target_date=target_date,
                conflict_type=ConflictType.MAX_DAILY_LOAD_EXCEEDED,
                severity=ConflictSeverity.MEDIUM,
                is_mandatory=True,
                description=(
                    f"{emp.full_name} has {len(emp_entries)} process assignments on {target_date.isoformat()}, "
                    f"exceeding limit of {emp.max_assignments_per_day}."
                ),
                suggested_resolution="Reassign excess processes to another trained team member.",
                employee_id=emp.id,
            )

        # Check assignment validity & holiday/operating rule violations
        for entry in emp_entries:
            if not entry.brand_id or not entry.process_id:
                continue
            has_valid_assignment = any(
                a.employee_id == emp.id
                and a.brand_id == entry.brand_id
                and a.process_id == entry.process_id
                and is_assignment_effective(a, target_date)
                for a in assignments
            )
            has_skill = entry.process_id in emp_skill_ids.get(emp.id, set())
            if not has_valid_assignment and not has_skill:
                brand = brands.get(entry.brand_id)
                proc = processes.get(entry.process_id)
                _add_conflict(
                    target_date=target_date,
                    conflict_type=ConflictType.INVALID_ASSIGNMENT,
                    severity=ConflictSeverity.HIGH,
                    is_mandatory=True,
                    description=(
                        f"{emp.full_name} is assigned to {brand.name if brand else entry.brand_id} / "
                        f"{proc.name if proc else entry.process_id} without an active assignment or matching skill."
                    ),
                    suggested_resolution="Create a valid assignment record or replace with an assigned employee.",
                    brand_id=entry.brand_id,
                    process_id=entry.process_id,
                    employee_id=emp.id,
                )

            rule = rule_map.get((entry.brand_id, entry.process_id))
            if rule and not is_rule_operating_on_date(rule, target_date, global_holidays, brand_holidays):
                brand = brands.get(entry.brand_id)
                proc = processes.get(entry.process_id)
                _add_conflict(
                    target_date=target_date,
                    conflict_type=ConflictType.ASSIGNED_ON_HOLIDAY,
                    severity=ConflictSeverity.MEDIUM,
                    is_mandatory=False,
                    description=(
                        f"{emp.full_name} is scheduled on a non-operating day/holiday for "
                        f"{brand.name if brand else entry.brand_id} / {proc.name if proc else entry.process_id} "
                        f"on {target_date.isoformat()}."
                    ),
                    suggested_resolution="Remove the unnecessary shift or update the operating calendar rule.",
                    brand_id=entry.brand_id,
                    process_id=entry.process_id,
                    employee_id=emp.id,
                )

    # 2. Weekly max working days check
    for (emp_id, week_key), worked_dates in sorted(working_days_by_emp_week.items()):
        emp = employees.get(emp_id)
        if emp and len(worked_dates) > emp.max_working_days_per_week:
            latest_date = max(worked_dates)
            _add_conflict(
                target_date=latest_date,
                conflict_type=ConflictType.MAX_WEEKLY_DAYS_EXCEEDED,
                severity=ConflictSeverity.MEDIUM,
                is_mandatory=True,
                description=(
                    f"{emp.full_name} is scheduled {len(worked_dates)} days in ISO week {week_key[1]} "
                    f"({week_key[0]}), exceeding max {emp.max_working_days_per_week} working days/week."
                ),
                suggested_resolution="Assign a weekly off and cover the gap with a backup resource.",
                employee_id=emp.id,
            )

    # 3. Required process coverage validation
    for rule in rules:
        brand = brands.get(rule.brand_id)
        proc = processes.get(rule.process_id)
        if not brand or not proc or not brand.is_active or not proc.is_active:
            continue

        for target_date in month_dates:
            if not is_rule_operating_on_date(rule, target_date, global_holidays, brand_holidays):
                continue

            req = get_required_staffing_for_date(rule, target_date)
            slot_entries = working_by_slot.get((target_date, brand.id, proc.id), [])
            # Count unique valid (non-blocked) assigned employees working this slot
            valid_working_ids: Set[int] = set()
            for entry in slot_entries:
                emp = employees.get(entry.employee_id)
                if emp and get_employee_block_reason(emp, target_date, approved_leaves, used_comp_offs, availability_map) is None:
                    valid_working_ids.add(emp.id)

            actual = len(valid_working_ids)
            if actual >= req:
                continue

            gap = req - actual
            # Count eligible assigned employees on this brand-process who aren't blocked
            assigned_emps = [
                a.employee_id
                for a in assignments
                if a.brand_id == brand.id and a.process_id == proc.id and is_assignment_effective(a, target_date)
            ]
            available_assigned = [
                eid
                for eid in set(assigned_emps)
                if eid in employees
                and get_employee_block_reason(employees[eid], target_date, approved_leaves, used_comp_offs, availability_map) is None
            ]

            backups = recommend_backups(
                db=db,
                roster_id=roster_id,
                target_date=target_date,
                brand_id=brand.id,
                process_id=proc.id,
                required_shift=rule.default_shift.value,
                limit=2,
            )
            backup_hint = (
                f"Suggested backup(s): {', '.join(f'{b.employee_name} ({b.employee_code})' for b in backups)}."
                if backups
                else "No eligible backup found with remaining capacity; assign a cross-trained floater or add staffing."
            )

            is_avail_trigger = target_date in availability_triggered_dates
            if is_avail_trigger and availability_triggered_employee_id in assigned_emps:
                c_type = ConflictType.AVAILABILITY_CHANGE_GAP
                severity = ConflictSeverity.CRITICAL
                desc = (
                    f"Availability change left {brand.name} / {proc.name} with {actual}/{req} coverage "
                    f"on {target_date.isoformat()} (gap: {gap})."
                )
            elif actual == 0 and len(available_assigned) == 0:
                c_type = ConflictType.NO_AVAILABLE_EMPLOYEE
                severity = ConflictSeverity.CRITICAL
                desc = (
                    f"No available employee assigned to {brand.name} / {proc.name} on "
                    f"{target_date.isoformat()} (required: {req}, actual: 0)."
                )
            elif actual == 0:
                c_type = ConflictType.COVERAGE_MISSING
                severity = ConflictSeverity.CRITICAL
                desc = (
                    f"Coverage completely missing for {brand.name} / {proc.name} on "
                    f"{target_date.isoformat()} (required: {req}, actual: 0; "
                    f"likely weekly-off/capacity constraint)."
                )
            else:
                c_type = ConflictType.INSUFFICIENT_STAFFING
                severity = ConflictSeverity.HIGH
                desc = (
                    f"Insufficient staffing for {brand.name} / {proc.name} on {target_date.isoformat()}: "
                    f"{actual}/{req} scheduled (gap: {gap})."
                )

            _add_conflict(
                target_date=target_date,
                conflict_type=c_type,
                severity=severity,
                is_mandatory=True,
                description=desc,
                suggested_resolution=backup_hint,
                brand_id=brand.id,
                process_id=proc.id,
            )

    db.add_all(new_conflicts)
    db.flush()

    coverage = compute_roster_coverage(db, roster)
    open_mandatory = sum(
        1 for c in new_conflicts if c.is_mandatory and c.resolution_status == ConflictResolutionStatus.OPEN
    )
    warning_count = sum(
        1 for c in new_conflicts if not c.is_mandatory and c.resolution_status == ConflictResolutionStatus.OPEN
    )

    roster.total_required_slots = coverage["total_required_slots"]
    roster.total_covered_slots = coverage["total_covered_slots"]
    roster.coverage_percentage = coverage["coverage_percentage"]
    roster.mandatory_conflict_count = open_mandatory
    roster.warning_count = warning_count
    roster.validated_at = datetime.now(timezone.utc)

    # Never leave a roster with open mandatory conflicts marked as VALIDATED
    if open_mandatory > 0 and roster.status == RosterStatus.VALIDATED:
        roster.status = RosterStatus.DRAFT

    db.flush()
    return {
        "coverage": coverage,
        "mandatory_conflict_count": open_mandatory,
        "warning_count": warning_count,
        "total_conflicts": len(new_conflicts),
    }
