"""Dashboard summary, analytics charts, and operational alerts — strictly DB-computed."""

from collections import defaultdict
from datetime import date, timedelta
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models.calendar import LeaveRequest, LeaveStatus
from app.models.organization import (
    Assignment,
    AssignmentStatus,
    Brand,
    Employee,
    Pod,
    Process,
)
from app.models.roster import (
    ConflictResolutionStatus,
    Roster,
    RosterEntry,
    RosterEntryStatus,
    SchedulingConflict,
)
from app.services.validation_engine import compute_roster_coverage


def _get_active_roster(db: Session, roster_id: Optional[int] = None, reference_date: Optional[date] = None) -> Optional[Roster]:
    if roster_id is not None:
        return db.get(Roster, roster_id)
    ref = reference_date or date.today()
    roster = db.scalar(
        select(Roster)
        .where(Roster.year == ref.year, Roster.month == ref.month)
        .order_by(Roster.version.desc())
    )
    if roster is not None:
        return roster
    return db.scalar(select(Roster).order_by(Roster.year.desc(), Roster.month.desc(), Roster.version.desc()))


def get_dashboard_summary(db: Session, roster_id: Optional[int] = None) -> dict:
    today = date.today()
    total_employees = db.scalar(select(func.count(Employee.id))) or 0
    active_employees = db.scalar(select(func.count(Employee.id)).where(Employee.is_active.is_(True))) or 0
    total_brands = db.scalar(select(func.count(Brand.id)).where(Brand.is_active.is_(True))) or 0
    total_pods = db.scalar(select(func.count(Pod.id)).where(Pod.is_active.is_(True))) or 0
    total_processes = db.scalar(select(func.count(Process.id)).where(Process.is_active.is_(True))) or 0

    roster = _get_active_roster(db, roster_id, today)

    working_today = 0
    on_leave_today = 0
    on_weekly_off_today = 0
    total_conflicts = 0
    mandatory_conflicts = 0
    coverage_percentage = 0.0
    effective_date = today

    if roster is not None:
        # Use today if inside roster month, else first day of roster month for meaningful demo stats
        if today.year == roster.year and today.month == roster.month:
            effective_date = today
        else:
            effective_date = date(roster.year, roster.month, 1)

        day_entries = list(
            db.scalars(
                select(RosterEntry).where(
                    RosterEntry.roster_id == roster.id,
                    RosterEntry.date == effective_date,
                )
            )
        )
        emp_statuses: dict[int, set[RosterEntryStatus]] = defaultdict(set)
        for e in day_entries:
            emp_statuses[e.employee_id].add(e.entry_status)

        for statuses in emp_statuses.values():
            if RosterEntryStatus.WORKING in statuses:
                working_today += 1
            elif RosterEntryStatus.LEAVE in statuses or RosterEntryStatus.COMP_OFF in statuses:
                on_leave_today += 1
            elif RosterEntryStatus.WEEKLY_OFF in statuses:
                on_weekly_off_today += 1

        total_conflicts = (
            db.scalar(
                select(func.count(SchedulingConflict.id)).where(
                    SchedulingConflict.roster_id == roster.id,
                    SchedulingConflict.resolution_status == ConflictResolutionStatus.OPEN,
                )
            )
            or 0
        )
        mandatory_conflicts = roster.mandatory_conflict_count
        coverage_percentage = roster.coverage_percentage

    # Fallback leave count from approved leave table if no roster entries for today
    if roster is None:
        on_leave_today = (
            db.scalar(
                select(func.count(func.distinct(LeaveRequest.employee_id))).where(
                    LeaveRequest.status == LeaveStatus.APPROVED,
                    LeaveRequest.start_date <= today,
                    LeaveRequest.end_date >= today,
                )
            )
            or 0
        )

    pending_leaves_count = (
        db.scalar(select(func.count(LeaveRequest.id)).where(LeaveRequest.status == LeaveStatus.PENDING)) or 0
    )

    return {
        "total_employees": total_employees,
        "active_employees": active_employees,
        "total_brands": total_brands,
        "total_pods": total_pods,
        "total_processes": total_processes,
        "working_today": working_today,
        "on_leave_today": on_leave_today,
        "on_weekly_off_today": on_weekly_off_today,
        "total_conflicts": total_conflicts,
        "mandatory_conflicts": mandatory_conflicts,
        "pending_leaves": pending_leaves_count,
        "coverage_percentage": coverage_percentage,
        "active_roster_id": roster.id if roster else None,
        "active_roster_name": roster.name if roster else None,
        "active_roster_status": roster.status.value if roster else None,
        "reference_date": effective_date.isoformat(),
    }


def get_dashboard_analytics(db: Session, roster_id: Optional[int] = None) -> dict:
    today = date.today()
    pods = list(db.scalars(select(Pod).where(Pod.is_active.is_(True)).order_by(Pod.code)))
    brands = list(db.scalars(select(Brand).where(Brand.is_active.is_(True)).order_by(Brand.code)))
    processes = list(db.scalars(select(Process).where(Process.is_active.is_(True)).order_by(Process.code)))
    employees = list(db.scalars(select(Employee).where(Employee.is_active.is_(True))))
    assignments = list(db.scalars(select(Assignment).where(Assignment.status == AssignmentStatus.ACTIVE)))

    # 1. Employee distribution by pod
    pod_counts = defaultdict(int)
    for e in employees:
        if e.pod_id:
            pod_counts[e.pod_id] += 1
    employees_by_pod = [
        {"name": p.name, "code": p.code, "employees": pod_counts.get(p.id, 0)} for p in pods
    ]

    # 2. Employee allocation by brand
    brand_emp_sets = defaultdict(set)
    for a in assignments:
        brand_emp_sets[a.brand_id].add(a.employee_id)
    employees_by_brand = [
        {"name": b.name, "code": b.code, "employees": len(brand_emp_sets.get(b.id, set()))} for b in brands
    ]

    # 3. Process-wise employee distribution
    proc_emp_sets = defaultdict(set)
    for a in assignments:
        proc_emp_sets[a.process_id].add(a.employee_id)
    employees_by_process = [
        {"name": p.name, "code": p.code, "employees": len(proc_emp_sets.get(p.id, set()))} for p in processes
    ]

    roster = _get_active_roster(db, roster_id, today)
    working_vs_off = []
    daily_staffing = []
    coverage_by_brand = []
    alerts = {
        "understaffed_brands": [],
        "process_gaps": [],
        "overlapping_conflicts": [],
        "upcoming_leaves": [],
        "open_conflicts": [],
    }

    if roster is not None:
        entries = list(db.scalars(select(RosterEntry).where(RosterEntry.roster_id == roster.id)))
        # Deduplicate per (date, employee) for headcount charts
        emp_day_status: dict[tuple[date, int], RosterEntryStatus] = {}
        for e in entries:
            key = (e.date, e.employee_id)
            if e.entry_status == RosterEntryStatus.WORKING:
                emp_day_status[key] = RosterEntryStatus.WORKING
            elif key not in emp_day_status:
                emp_day_status[key] = e.entry_status

        status_totals = defaultdict(int)
        daily_headcount: dict[date, dict[str, int]] = defaultdict(
            lambda: {"working": 0, "off": 0, "leave": 0, "holiday": 0}
        )
        for (d, _eid), st in emp_day_status.items():
            status_totals[st.value] += 1
            if st == RosterEntryStatus.WORKING:
                daily_headcount[d]["working"] += 1
            elif st in (RosterEntryStatus.LEAVE, RosterEntryStatus.COMP_OFF, RosterEntryStatus.UNAVAILABLE):
                daily_headcount[d]["leave"] += 1
            elif st == RosterEntryStatus.HOLIDAY:
                daily_headcount[d]["holiday"] += 1
            else:
                daily_headcount[d]["off"] += 1

        working_vs_off = [
            {"name": "Working", "value": status_totals.get("WORKING", 0), "color": "#1e3a8a"},
            {"name": "Weekly Off", "value": status_totals.get("WEEKLY_OFF", 0), "color": "#64748b"},
            {"name": "Leave / Comp-Off", "value": status_totals.get("LEAVE", 0) + status_totals.get("COMP_OFF", 0), "color": "#d97706"},
            {"name": "Holiday", "value": status_totals.get("HOLIDAY", 0), "color": "#0d9488"},
            {"name": "Unavailable", "value": status_totals.get("UNAVAILABLE", 0), "color": "#dc2626"},
        ]

        coverage = compute_roster_coverage(db, roster)
        coverage_by_brand = coverage["by_brand"]
        for row in coverage["daily_coverage"]:
            d = date.fromisoformat(row["date"])
            hc = daily_headcount.get(d, {"working": 0, "off": 0, "leave": 0, "holiday": 0})
            daily_staffing.append(
                {
                    "date": row["date"],
                    "day": d.day,
                    "required": row["required"],
                    "covered": row["covered"],
                    "gap": row["gap"],
                    "working": hc["working"],
                    "off": hc["off"],
                    "leave": hc["leave"],
                }
            )

        alerts["understaffed_brands"] = [b for b in coverage["by_brand"] if b["gap_slots"] > 0]
        alerts["process_gaps"] = [p for p in coverage["by_process"] if p["gap_slots"] > 0]

        conflicts = list(
            db.scalars(
                select(SchedulingConflict)
                .where(
                    SchedulingConflict.roster_id == roster.id,
                    SchedulingConflict.resolution_status == ConflictResolutionStatus.OPEN,
                )
                .order_by(SchedulingConflict.is_mandatory.desc(), SchedulingConflict.date.asc())
            )
        )
        alerts["overlapping_conflicts"] = [
            {
                "id": c.id,
                "date": c.date.isoformat(),
                "type": c.conflict_type.value,
                "severity": c.severity.value,
                "description": c.description,
            }
            for c in conflicts
            if c.conflict_type.value in ("OVERLAPPING_INCOMPATIBLE_SHIFTS", "DUPLICATE_ENTRY", "ASSIGNED_ON_LEAVE")
        ][:10]
        alerts["open_conflicts"] = [
            {
                "id": c.id,
                "date": c.date.isoformat(),
                "type": c.conflict_type.value,
                "severity": c.severity.value,
                "is_mandatory": c.is_mandatory,
                "description": c.description,
            }
            for c in conflicts[:12]
        ]

    # Upcoming planned / approved / pending leaves (next 45 days)
    upcoming = list(
        db.scalars(
            select(LeaveRequest)
            .options(joinedload(LeaveRequest.employee))
            .where(
                LeaveRequest.status.in_([LeaveStatus.APPROVED, LeaveStatus.PENDING]),
                LeaveRequest.end_date >= today,
                LeaveRequest.start_date <= today + timedelta(days=45),
            )
            .order_by(LeaveRequest.start_date.asc())
            .limit(10)
        )
    )
    alerts["upcoming_leaves"] = [
        {
            "id": lv.id,
            "employee_id": lv.employee_id,
            "employee_name": lv.employee.full_name if lv.employee else "",
            "leave_type": lv.leave_type.value,
            "status": lv.status.value,
            "start_date": lv.start_date.isoformat(),
            "end_date": lv.end_date.isoformat(),
        }
        for lv in upcoming
    ]

    return {
        "employees_by_pod": employees_by_pod,
        "employees_by_brand": employees_by_brand,
        "employees_by_process": employees_by_process,
        "working_vs_off": working_vs_off,
        "daily_staffing": daily_staffing,
        "coverage_by_brand": coverage_by_brand,
        "alerts": alerts,
    }
