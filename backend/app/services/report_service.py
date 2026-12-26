"""Reporting service with 8 operational reports and CSV / Excel (openpyxl) export."""

import csv
import io
from collections import defaultdict
from datetime import date
from typing import Any, List, Optional, Tuple

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import NotFoundError
from app.models.calendar import LeaveRequest
from app.models.organization import Brand, Employee, Pod, Process
from app.models.roster import (
    Roster,
    RosterEntry,
    RosterEntryStatus,
    SchedulingConflict,
)
from app.services.calendar_utils import WEEKDAY_NAMES
from app.services.validation_engine import compute_roster_coverage


def _get_target_roster(db: Session, roster_id: Optional[int]) -> Roster:
    if roster_id is not None:
        roster = db.get(Roster, roster_id)
        if roster is None:
            raise NotFoundError("Roster not found")
        return roster
    roster = db.scalar(select(Roster).order_by(Roster.year.desc(), Roster.month.desc(), Roster.version.desc()))
    if roster is None:
        raise NotFoundError("No roster found yet. Generate a monthly roster first.")
    return roster


def build_report(
    db: Session,
    report_type: str,
    roster_id: Optional[int] = None,
    pod_id: Optional[int] = None,
    brand_id: Optional[int] = None,
) -> Tuple[str, List[str], List[List[Any]]]:
    """Return (title, headers, rows) for one of the 8 supported operational reports."""
    roster = _get_target_roster(db, roster_id)
    employees = {e.id: e for e in db.scalars(select(Employee).options(joinedload(Employee.pod)))}
    brands = {b.id: b for b in db.scalars(select(Brand))}
    processes = {p.id: p for p in db.scalars(select(Process))}
    pods = {p.id: p for p in db.scalars(select(Pod))}

    entries = list(db.scalars(select(RosterEntry).where(RosterEntry.roster_id == roster.id)))
    if pod_id is not None:
        entries = [e for e in entries if e.employee_id in employees and employees[e.employee_id].pod_id == pod_id]
    if brand_id is not None:
        entries = [e for e in entries if e.brand_id == brand_id or e.entry_status != RosterEntryStatus.WORKING]

    if report_type == "attendance":
        headers = [
            "Employee Code", "Employee Name", "Pod", "Working Days", "Total Process Slots",
            "Weekly Offs", "Leaves", "Comp-Offs", "Holidays", "Unavailable Days",
        ]
        emp_stats: dict[int, dict[str, Any]] = defaultdict(
            lambda: {
                "working_dates": set(), "slots": 0, "off_dates": set(),
                "leave_dates": set(), "comp_off_dates": set(), "holiday_dates": set(), "unavail_dates": set(),
            }
        )
        for e in entries:
            st = emp_stats[e.employee_id]
            if e.entry_status == RosterEntryStatus.WORKING:
                st["working_dates"].add(e.date)
                st["slots"] += 1
            elif e.entry_status == RosterEntryStatus.WEEKLY_OFF:
                st["off_dates"].add(e.date)
            elif e.entry_status == RosterEntryStatus.LEAVE:
                st["leave_dates"].add(e.date)
            elif e.entry_status == RosterEntryStatus.COMP_OFF:
                st["comp_off_dates"].add(e.date)
            elif e.entry_status == RosterEntryStatus.HOLIDAY:
                st["holiday_dates"].add(e.date)
            elif e.entry_status == RosterEntryStatus.UNAVAILABLE:
                st["unavail_dates"].add(e.date)

        rows = []
        for eid in sorted(emp_stats.keys(), key=lambda x: employees[x].employee_code if x in employees else str(x)):
            emp = employees.get(eid)
            if not emp:
                continue
            st = emp_stats[eid]
            rows.append([
                emp.employee_code,
                emp.full_name,
                emp.pod.name if emp.pod else "-",
                len(st["working_dates"]),
                st["slots"],
                len(st["off_dates"]),
                len(st["leave_dates"]),
                len(st["comp_off_dates"]),
                len(st["holiday_dates"]),
                len(st["unavail_dates"]),
            ])
        return (f"Monthly Attendance Summary - {roster.name}", headers, rows)

    if report_type == "brand_coverage":
        cov = compute_roster_coverage(db, roster)
        headers = ["Brand Code", "Brand Name", "Required Slots", "Covered Slots", "Gap Slots", "Coverage %", "Days With Gaps"]
        rows = [
            [
                b["code"], b["name"], b["required_slots"], b["covered_slots"],
                b["gap_slots"], b["coverage_percentage"], b["gap_days_count"],
            ]
            for b in cov["by_brand"]
            if brand_id is None or b["id"] == brand_id
        ]
        return (f"Brand-Wise Coverage Report - {roster.name}", headers, rows)

    if report_type == "process_staffing":
        cov = compute_roster_coverage(db, roster)
        headers = ["Process Code", "Process Name", "Required Slots", "Covered Slots", "Gap Slots", "Coverage %", "Days With Gaps"]
        rows = [
            [
                p["code"], p["name"], p["required_slots"], p["covered_slots"],
                p["gap_slots"], p["coverage_percentage"], p["gap_days_count"],
            ]
            for p in cov["by_process"]
        ]
        return (f"Process-Wise Staffing Report - {roster.name}", headers, rows)

    if report_type == "pod_workload":
        headers = ["Pod Code", "Pod Name", "Pod Lead", "Active Employees", "Total Working Days", "Total Process Slots", "Avg Days / Employee", "Weekly Offs"]
        pod_data: dict[int, dict[str, Any]] = defaultdict(
            lambda: {"emps": set(), "emp_days": set(), "slots": 0, "offs": set()}
        )
        for e in entries:
            emp = employees.get(e.employee_id)
            if not emp or not emp.pod_id:
                continue
            pd = pod_data[emp.pod_id]
            pd["emps"].add(emp.id)
            if e.entry_status == RosterEntryStatus.WORKING:
                pd["emp_days"].add((emp.id, e.date))
                pd["slots"] += 1
            elif e.entry_status == RosterEntryStatus.WEEKLY_OFF:
                pd["offs"].add((emp.id, e.date))

        rows = []
        for pid in sorted(pods.keys(), key=lambda x: pods[x].code):
            if pod_id is not None and pid != pod_id:
                continue
            pod = pods[pid]
            pd = pod_data[pid]
            lead_name = employees[pod.pod_lead_id].full_name if pod.pod_lead_id in employees else "-"
            emp_cnt = len(pd["emps"])
            work_days = len(pd["emp_days"])
            avg_days = round(work_days / emp_cnt, 2) if emp_cnt else 0.0
            rows.append([pod.code, pod.name, lead_name, emp_cnt, work_days, pd["slots"], avg_days, len(pd["offs"])])
        return (f"Pod-Wise Workload Report - {roster.name}", headers, rows)

    if report_type == "weekly_off_distribution":
        headers = ["Employee Code", "Employee Name", "Pod", "Preferred Off", *WEEKDAY_NAMES, "Total Weekly Offs"]
        dist: dict[int, list[int]] = defaultdict(lambda: [0] * 7)
        for e in entries:
            if e.entry_status == RosterEntryStatus.WEEKLY_OFF:
                dist[e.employee_id][e.date.weekday()] += 1
        rows = []
        for eid in sorted(employees.keys(), key=lambda x: employees[x].employee_code):
            emp = employees[eid]
            if pod_id is not None and emp.pod_id != pod_id:
                continue
            counts = dist[eid]
            rows.append([
                emp.employee_code, emp.full_name, emp.pod.name if emp.pod else "-",
                WEEKDAY_NAMES[emp.preferred_weekly_off], *counts, sum(counts),
            ])
        return (f"Weekly-Off Distribution - {roster.name}", headers, rows)

    if report_type == "leave_summary":
        month_start = date(roster.year, roster.month, 1)
        next_m = date(roster.year + 1, 1, 1) if roster.month == 12 else date(roster.year, roster.month + 1, 1)
        leaves = list(
            db.scalars(
                select(LeaveRequest)
                .options(joinedload(LeaveRequest.employee).joinedload(Employee.pod))
                .where(LeaveRequest.start_date < next_m, LeaveRequest.end_date >= month_start)
                .order_by(LeaveRequest.start_date)
            )
        )
        headers = ["Leave ID", "Employee Code", "Employee Name", "Pod", "Leave Type", "Start Date", "End Date", "Days", "Status", "Reason"]
        rows = []
        for lv in leaves:
            if pod_id is not None and lv.employee and lv.employee.pod_id != pod_id:
                continue
            days = (lv.end_date - lv.start_date).days + 1
            rows.append([
                lv.id,
                lv.employee.employee_code if lv.employee else "-",
                lv.employee.full_name if lv.employee else "-",
                lv.employee.pod.name if (lv.employee and lv.employee.pod) else "-",
                lv.leave_type.value,
                lv.start_date.isoformat(),
                lv.end_date.isoformat(),
                days,
                lv.status.value,
                lv.reason or "",
            ])
        return (f"Leave Summary - {roster.name}", headers, rows)

    if report_type == "conflicts":
        conflicts = list(
            db.scalars(
                select(SchedulingConflict)
                .where(SchedulingConflict.roster_id == roster.id)
                .order_by(SchedulingConflict.is_mandatory.desc(), SchedulingConflict.date.asc())
            )
        )
        headers = [
            "Conflict ID", "Date", "Brand", "Process", "Employee", "Conflict Type",
            "Severity", "Mandatory", "Status", "Description", "Suggested Resolution",
        ]
        rows = []
        for c in conflicts:
            if brand_id is not None and c.brand_id != brand_id:
                continue
            rows.append([
                c.id,
                c.date.isoformat(),
                brands[c.brand_id].name if c.brand_id in brands else "-",
                processes[c.process_id].name if c.process_id in processes else "-",
                employees[c.employee_id].full_name if c.employee_id in employees else "-",
                c.conflict_type.value,
                c.severity.value,
                "Yes" if c.is_mandatory else "No",
                c.resolution_status.value,
                c.description,
                c.suggested_resolution or "",
            ])
        return (f"Conflict & Gap Report - {roster.name}", headers, rows)

    # Default: monthly_roster summary (full detailed rows)
    headers = ["Date", "Weekday", "Employee Code", "Employee Name", "Pod", "Brand", "Process", "Shift", "Status", "Source", "Notes"]
    rows = []
    for e in sorted(entries, key=lambda x: (x.date, employees[x.employee_id].employee_code if x.employee_id in employees else "")):
        emp = employees.get(e.employee_id)
        rows.append([
            e.date.isoformat(),
            WEEKDAY_NAMES[e.date.weekday()],
            emp.employee_code if emp else "-",
            emp.full_name if emp else "-",
            emp.pod.name if (emp and emp.pod) else "-",
            brands[e.brand_id].name if e.brand_id in brands else "-",
            processes[e.process_id].name if e.process_id in processes else "-",
            e.shift,
            e.entry_status.value,
            e.source.value,
            e.notes or "",
        ])
    return (f"Monthly Roster Export - {roster.name}", headers, rows)


def export_to_csv(headers: List[str], rows: List[List[Any]]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8-sig")


def export_to_excel(title: str, headers: List[str], rows: List[List[Any]]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = title[:31]

    header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font

    for row in rows:
        ws.append(row)

    # Auto-size columns reasonably
    for col_idx, col_name in enumerate(headers, start=1):
        max_len = len(str(col_name))
        for r in rows[:200]:
            if col_idx - 1 < len(r):
                max_len = max(max_len, min(60, len(str(r[col_idx - 1]))))
        ws.column_dimensions[ws.cell(row=1, column=col_idx).column_letter].width = max_len + 3

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()
