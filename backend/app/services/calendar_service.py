"""Service layer for operating rules, weekly-off rules, availability, holidays, leaves, and comp-offs."""

from datetime import date, datetime, timezone
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.models.calendar import (
    CompOff,
    CompOffStatus,
    EmployeeAvailability,
    Holiday,
    LeaveRequest,
    LeaveStatus,
    OperatingRule,
    WeeklyOffRule,
)
from app.models.organization import Brand, CalendarType, Employee, Process
from app.models.roster import Roster, RosterStatus
from app.models.user import User
from app.schemas.calendar import (
    CompOffCreate,
    CompOffResponse,
    CompOffUpdate,
    EmployeeAvailabilityResponse,
    EmployeeAvailabilityUpsert,
    HolidayCreate,
    HolidayResponse,
    HolidayUpdate,
    LeaveRequestCreate,
    LeaveRequestResponse,
    OperatingRuleCreate,
    OperatingRuleResponse,
    OperatingRuleUpdate,
    WeeklyOffRuleResponse,
    WeeklyOffRuleUpsert,
)
from app.services.calendar_utils import resolve_default_weekdays
from app.services.validation_engine import validate_roster


def _revalidate_draft_rosters_for_dates(
    db: Session,
    start_date: date,
    end_date: date,
    employee_id: Optional[int] = None,
) -> None:
    """Trigger immediate revalidation of draft/validated rosters overlapping modified dates."""
    target_months = set()
    cursor = date(start_date.year, start_date.month, 1)
    end_month = date(end_date.year, end_date.month, 1)
    while cursor <= end_month:
        target_months.add((cursor.year, cursor.month))
        if cursor.month == 12:
            cursor = date(cursor.year + 1, 1, 1)
        else:
            cursor = date(cursor.year, cursor.month + 1, 1)

    affected_dates = set()
    d = start_date
    while d <= end_date:
        affected_dates.add(d)
        d = date.fromordinal(d.toordinal() + 1)

    for year, month in target_months:
        rosters = list(
            db.scalars(
                select(Roster).where(
                    Roster.year == year,
                    Roster.month == month,
                    Roster.status.in_([RosterStatus.DRAFT, RosterStatus.VALIDATED]),
                )
            )
        )
        for roster in rosters:
            validate_roster(
                db,
                roster.id,
                preserve_resolved=True,
                availability_triggered_dates=affected_dates if employee_id else None,
                availability_triggered_employee_id=employee_id,
            )


# ---------- Operating Rules ----------
def serialize_operating_rule(rule: OperatingRule) -> OperatingRuleResponse:
    return OperatingRuleResponse(
        id=rule.id,
        brand_id=rule.brand_id,
        process_id=rule.process_id,
        calendar_type=rule.calendar_type,
        operating_weekdays=list(rule.operating_weekdays or []),
        operate_on_holidays=rule.operate_on_holidays,
        min_staffing_default=rule.min_staffing_default,
        weekday_min_staffing=dict(rule.weekday_min_staffing or {}),
        default_shift=rule.default_shift,
        notes=rule.notes,
        is_active=rule.is_active,
        brand_name=rule.brand.name if rule.brand else "",
        brand_code=rule.brand.code if rule.brand else "",
        process_name=rule.process.name if rule.process else "",
        process_code=rule.process.code if rule.process else "",
        created_at=rule.created_at,
        updated_at=rule.updated_at,
    )


def list_operating_rules(
    db: Session,
    brand_id: Optional[int] = None,
    process_id: Optional[int] = None,
) -> List[OperatingRuleResponse]:
    stmt = (
        select(OperatingRule)
        .options(joinedload(OperatingRule.brand), joinedload(OperatingRule.process))
        .order_by(OperatingRule.brand_id, OperatingRule.process_id)
    )
    if brand_id is not None:
        stmt = stmt.where(OperatingRule.brand_id == brand_id)
    if process_id is not None:
        stmt = stmt.where(OperatingRule.process_id == process_id)
    return [serialize_operating_rule(r) for r in db.scalars(stmt)]


def create_operating_rule(db: Session, payload: OperatingRuleCreate) -> OperatingRuleResponse:
    if not db.get(Brand, payload.brand_id):
        raise NotFoundError("Brand not found")
    if not db.get(Process, payload.process_id):
        raise NotFoundError("Process not found")
    existing = db.scalar(
        select(OperatingRule).where(
            OperatingRule.brand_id == payload.brand_id,
            OperatingRule.process_id == payload.process_id,
        )
    )
    if existing:
        raise ConflictError("An operating rule already exists for this brand and process")

    weekdays = resolve_default_weekdays(payload.calendar_type, payload.operating_weekdays)
    operate_holidays = True if payload.calendar_type == CalendarType.DAYS_365 else payload.operate_on_holidays
    rule = OperatingRule(
        brand_id=payload.brand_id,
        process_id=payload.process_id,
        calendar_type=payload.calendar_type,
        operating_weekdays=weekdays,
        operate_on_holidays=operate_holidays,
        min_staffing_default=payload.min_staffing_default,
        weekday_min_staffing=payload.weekday_min_staffing,
        default_shift=payload.default_shift,
        notes=payload.notes,
        is_active=payload.is_active,
    )
    db.add(rule)
    db.commit()
    rule = db.scalar(
        select(OperatingRule)
        .options(joinedload(OperatingRule.brand), joinedload(OperatingRule.process))
        .where(OperatingRule.id == rule.id)
    )
    return serialize_operating_rule(rule)


def update_operating_rule(db: Session, rule_id: int, payload: OperatingRuleUpdate) -> OperatingRuleResponse:
    rule = db.get(OperatingRule, rule_id)
    if rule is None:
        raise NotFoundError("Operating rule not found")
    data = payload.model_dump(exclude_unset=True)
    if "calendar_type" in data and "operating_weekdays" not in data:
        data["operating_weekdays"] = resolve_default_weekdays(data["calendar_type"])
    if data.get("calendar_type") == CalendarType.DAYS_365:
        data["operate_on_holidays"] = True

    for k, v in data.items():
        setattr(rule, k, v)
    db.flush()

    # Revalidate all DRAFT / VALIDATED rosters so rule changes are reflected immediately
    for roster in db.scalars(
        select(Roster).where(Roster.status.in_([RosterStatus.DRAFT, RosterStatus.VALIDATED]))
    ):
        validate_roster(db, roster.id, preserve_resolved=True)

    db.commit()
    rule = db.scalar(
        select(OperatingRule)
        .options(joinedload(OperatingRule.brand), joinedload(OperatingRule.process))
        .where(OperatingRule.id == rule.id)
    )
    return serialize_operating_rule(rule)


def delete_operating_rule(db: Session, rule_id: int) -> None:
    rule = db.get(OperatingRule, rule_id)
    if rule is None:
        raise NotFoundError("Operating rule not found")
    db.delete(rule)
    db.commit()


# ---------- Weekly Off Rules ----------
def list_weekly_off_rules(db: Session) -> List[WeeklyOffRuleResponse]:
    rows = list(
        db.scalars(
            select(WeeklyOffRule)
            .options(joinedload(WeeklyOffRule.employee))
            .order_by(WeeklyOffRule.employee_id)
        )
    )
    return [
        WeeklyOffRuleResponse(
            id=r.id,
            employee_id=r.employee_id,
            preferred_day=r.preferred_day,
            secondary_day=r.secondary_day,
            fixed_day_off=r.fixed_day_off,
            days_off_per_week=r.days_off_per_week,
            pattern=r.pattern,
            effective_from=r.effective_from,
            notes=r.notes,
            employee_name=r.employee.full_name if r.employee else "",
            employee_code=r.employee.employee_code if r.employee else "",
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
        for r in rows
    ]


def upsert_weekly_off_rule(db: Session, payload: WeeklyOffRuleUpsert) -> WeeklyOffRuleResponse:
    emp = db.get(Employee, payload.employee_id)
    if emp is None:
        raise NotFoundError("Employee not found")
    rule = db.scalar(select(WeeklyOffRule).where(WeeklyOffRule.employee_id == payload.employee_id))
    if rule is None:
        rule = WeeklyOffRule(**payload.model_dump())
        db.add(rule)
    else:
        for k, v in payload.model_dump().items():
            setattr(rule, k, v)
    # Keep employee quick-preference columns in sync
    emp.preferred_weekly_off = payload.preferred_day
    emp.secondary_weekly_off = payload.secondary_day
    emp.max_working_days_per_week = max(1, 7 - payload.days_off_per_week)
    db.flush()

    for roster in db.scalars(
        select(Roster).where(Roster.status.in_([RosterStatus.DRAFT, RosterStatus.VALIDATED]))
    ):
        validate_roster(db, roster.id, preserve_resolved=True)

    db.commit()
    db.refresh(rule)
    return WeeklyOffRuleResponse(
        id=rule.id,
        employee_id=rule.employee_id,
        preferred_day=rule.preferred_day,
        secondary_day=rule.secondary_day,
        fixed_day_off=rule.fixed_day_off,
        days_off_per_week=rule.days_off_per_week,
        pattern=rule.pattern,
        effective_from=rule.effective_from,
        notes=rule.notes,
        employee_name=emp.full_name,
        employee_code=emp.employee_code,
        created_at=rule.created_at,
        updated_at=rule.updated_at,
    )


# ---------- Employee Availability ----------
def list_availability(
    db: Session,
    employee_id: Optional[int] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> List[EmployeeAvailabilityResponse]:
    stmt = (
        select(EmployeeAvailability)
        .options(joinedload(EmployeeAvailability.employee))
        .order_by(EmployeeAvailability.date.desc(), EmployeeAvailability.employee_id)
    )
    if employee_id is not None:
        stmt = stmt.where(EmployeeAvailability.employee_id == employee_id)
    if start_date is not None:
        stmt = stmt.where(EmployeeAvailability.date >= start_date)
    if end_date is not None:
        stmt = stmt.where(EmployeeAvailability.date <= end_date)
    rows = list(db.scalars(stmt))
    return [
        EmployeeAvailabilityResponse(
            id=r.id,
            employee_id=r.employee_id,
            date=r.date,
            status=r.status,
            available_shifts=r.available_shifts,
            reason=r.reason,
            employee_name=r.employee.full_name if r.employee else "",
            employee_code=r.employee.employee_code if r.employee else "",
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
        for r in rows
    ]


def upsert_availability(db: Session, payload: EmployeeAvailabilityUpsert, actor_id: int) -> EmployeeAvailabilityResponse:
    emp = db.get(Employee, payload.employee_id)
    if emp is None:
        raise NotFoundError("Employee not found")
    row = db.scalar(
        select(EmployeeAvailability).where(
            EmployeeAvailability.employee_id == payload.employee_id,
            EmployeeAvailability.date == payload.date,
        )
    )
    if row is None:
        row = EmployeeAvailability(
            employee_id=payload.employee_id,
            date=payload.date,
            status=payload.status,
            available_shifts=payload.available_shifts,
            reason=payload.reason,
            updated_by_id=actor_id,
        )
        db.add(row)
    else:
        row.status = payload.status
        row.available_shifts = payload.available_shifts
        row.reason = payload.reason
        row.updated_by_id = actor_id
    db.flush()

    _revalidate_draft_rosters_for_dates(db, payload.date, payload.date, employee_id=payload.employee_id)
    db.commit()
    db.refresh(row)
    return EmployeeAvailabilityResponse(
        id=row.id,
        employee_id=row.employee_id,
        date=row.date,
        status=row.status,
        available_shifts=row.available_shifts,
        reason=row.reason,
        employee_name=emp.full_name,
        employee_code=emp.employee_code,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def delete_availability(db: Session, availability_id: int) -> None:
    row = db.get(EmployeeAvailability, availability_id)
    if row is None:
        raise NotFoundError("Availability record not found")
    target_date = row.date
    db.delete(row)
    db.flush()
    _revalidate_draft_rosters_for_dates(db, target_date, target_date)
    db.commit()


# ---------- Holidays ----------
def serialize_holiday(h: Holiday) -> HolidayResponse:
    return HolidayResponse(
        id=h.id,
        name=h.name,
        date=h.date,
        description=h.description,
        holiday_type=h.holiday_type,
        is_global=h.is_global,
        brand_ids=[b.id for b in h.brands],
        brand_names=[b.name for b in h.brands],
        created_at=h.created_at,
        updated_at=h.updated_at,
    )


def list_holidays(db: Session, year: Optional[int] = None, month: Optional[int] = None) -> List[HolidayResponse]:
    stmt = select(Holiday).options(joinedload(Holiday.brands)).order_by(Holiday.date)
    rows = list(db.scalars(stmt).unique())
    if year is not None:
        rows = [r for r in rows if r.date.year == year]
    if month is not None:
        rows = [r for r in rows if r.date.month == month]
    return [serialize_holiday(h) for h in rows]


def create_holiday(db: Session, payload: HolidayCreate) -> HolidayResponse:
    holiday = Holiday(
        name=payload.name.strip(),
        date=payload.date,
        description=payload.description,
        holiday_type=payload.holiday_type,
        is_global=payload.is_global,
    )
    if not payload.is_global and payload.brand_ids:
        holiday.brands = list(db.scalars(select(Brand).where(Brand.id.in_(payload.brand_ids))))
    db.add(holiday)
    db.flush()
    _revalidate_draft_rosters_for_dates(db, payload.date, payload.date)
    db.commit()
    holiday = db.scalar(select(Holiday).options(joinedload(Holiday.brands)).where(Holiday.id == holiday.id))
    return serialize_holiday(holiday)


def update_holiday(db: Session, holiday_id: int, payload: HolidayUpdate) -> HolidayResponse:
    holiday = db.scalar(select(Holiday).options(joinedload(Holiday.brands)).where(Holiday.id == holiday_id))
    if holiday is None:
        raise NotFoundError("Holiday not found")
    data = payload.model_dump(exclude_unset=True)
    brand_ids = data.pop("brand_ids", None)
    for k, v in data.items():
        setattr(holiday, k, v)
    if brand_ids is not None:
        holiday.brands = [] if holiday.is_global else list(db.scalars(select(Brand).where(Brand.id.in_(brand_ids))))
    db.flush()
    _revalidate_draft_rosters_for_dates(db, holiday.date, holiday.date)
    db.commit()
    holiday = db.scalar(select(Holiday).options(joinedload(Holiday.brands)).where(Holiday.id == holiday.id))
    return serialize_holiday(holiday)


def delete_holiday(db: Session, holiday_id: int) -> None:
    holiday = db.get(Holiday, holiday_id)
    if holiday is None:
        raise NotFoundError("Holiday not found")
    d = holiday.date
    db.delete(holiday)
    db.flush()
    _revalidate_draft_rosters_for_dates(db, d, d)
    db.commit()


# ---------- Leave Requests ----------
def serialize_leave(leave: LeaveRequest, user_map: dict[int, str]) -> LeaveRequestResponse:
    days_count = (leave.end_date - leave.start_date).days + 1
    return LeaveRequestResponse(
        id=leave.id,
        employee_id=leave.employee_id,
        employee_code=leave.employee.employee_code if leave.employee else "",
        employee_name=leave.employee.full_name if leave.employee else "",
        pod_name=leave.employee.pod.name if (leave.employee and leave.employee.pod) else None,
        leave_type=leave.leave_type,
        start_date=leave.start_date,
        end_date=leave.end_date,
        days_count=days_count,
        reason=leave.reason,
        status=leave.status,
        approved_by_id=leave.approved_by_id,
        approved_by_name=user_map.get(leave.approved_by_id) if leave.approved_by_id else None,
        approved_at=leave.approved_at,
        rejection_reason=leave.rejection_reason,
        created_at=leave.created_at,
        updated_at=leave.updated_at,
    )


def list_leaves(
    db: Session,
    employee_id: Optional[int] = None,
    status: Optional[LeaveStatus] = None,
    pod_id: Optional[int] = None,
) -> List[LeaveRequestResponse]:
    stmt = (
        select(LeaveRequest)
        .options(joinedload(LeaveRequest.employee).joinedload(Employee.pod))
        .order_by(LeaveRequest.start_date.desc(), LeaveRequest.id.desc())
    )
    if employee_id is not None:
        stmt = stmt.where(LeaveRequest.employee_id == employee_id)
    if status is not None:
        stmt = stmt.where(LeaveRequest.status == status)
    if pod_id is not None:
        emp_ids = select(Employee.id).where(Employee.pod_id == pod_id)
        stmt = stmt.where(LeaveRequest.employee_id.in_(emp_ids))
    rows = list(db.scalars(stmt).unique())
    user_map = {u.id: u.full_name for u in db.scalars(select(User))}
    return [serialize_leave(r, user_map) for r in rows]


def create_leave(db: Session, payload: LeaveRequestCreate) -> LeaveRequestResponse:
    if payload.end_date < payload.start_date:
        raise ValidationDomainError("end_date cannot be before start_date")
    emp = db.get(Employee, payload.employee_id)
    if emp is None or not emp.is_active:
        raise ValidationDomainError("Employee must exist and be active")

    leave = LeaveRequest(
        employee_id=payload.employee_id,
        leave_type=payload.leave_type,
        start_date=payload.start_date,
        end_date=payload.end_date,
        reason=payload.reason,
        status=LeaveStatus.PENDING,
    )
    db.add(leave)
    db.flush()
    _revalidate_draft_rosters_for_dates(db, leave.start_date, leave.end_date)
    db.commit()
    leave = db.scalar(
        select(LeaveRequest)
        .options(joinedload(LeaveRequest.employee).joinedload(Employee.pod))
        .where(LeaveRequest.id == leave.id)
    )
    user_map = {u.id: u.full_name for u in db.scalars(select(User))}
    return serialize_leave(leave, user_map)


def approve_leave(db: Session, leave_id: int, actor: User) -> LeaveRequestResponse:
    leave = db.scalar(
        select(LeaveRequest)
        .options(joinedload(LeaveRequest.employee).joinedload(Employee.pod))
        .where(LeaveRequest.id == leave_id)
    )
    if leave is None:
        raise NotFoundError("Leave request not found")
    if leave.status == LeaveStatus.CANCELLED:
        raise ValidationDomainError("Cancelled leave requests cannot be approved")

    leave.status = LeaveStatus.APPROVED
    leave.approved_by_id = actor.id
    leave.approved_at = datetime.now(timezone.utc)
    leave.rejection_reason = None
    db.flush()

    # Immediate conflict check on draft/validated rosters for the approved leave window
    _revalidate_draft_rosters_for_dates(db, leave.start_date, leave.end_date, employee_id=leave.employee_id)
    db.commit()
    user_map = {u.id: u.full_name for u in db.scalars(select(User))}
    return serialize_leave(leave, user_map)


def reject_leave(db: Session, leave_id: int, actor: User, rejection_reason: Optional[str] = None) -> LeaveRequestResponse:
    leave = db.scalar(
        select(LeaveRequest)
        .options(joinedload(LeaveRequest.employee).joinedload(Employee.pod))
        .where(LeaveRequest.id == leave_id)
    )
    if leave is None:
        raise NotFoundError("Leave request not found")
    leave.status = LeaveStatus.REJECTED
    leave.approved_by_id = actor.id
    leave.approved_at = datetime.now(timezone.utc)
    leave.rejection_reason = rejection_reason
    db.flush()
    _revalidate_draft_rosters_for_dates(db, leave.start_date, leave.end_date)
    db.commit()
    user_map = {u.id: u.full_name for u in db.scalars(select(User))}
    return serialize_leave(leave, user_map)


def cancel_leave(db: Session, leave_id: int) -> LeaveRequestResponse:
    leave = db.scalar(
        select(LeaveRequest)
        .options(joinedload(LeaveRequest.employee).joinedload(Employee.pod))
        .where(LeaveRequest.id == leave_id)
    )
    if leave is None:
        raise NotFoundError("Leave request not found")
    leave.status = LeaveStatus.CANCELLED
    db.flush()
    _revalidate_draft_rosters_for_dates(db, leave.start_date, leave.end_date)
    db.commit()
    user_map = {u.id: u.full_name for u in db.scalars(select(User))}
    return serialize_leave(leave, user_map)


# ---------- Comp Offs ----------
def list_comp_offs(db: Session, employee_id: Optional[int] = None) -> List[CompOffResponse]:
    stmt = select(CompOff).options(joinedload(CompOff.employee)).order_by(CompOff.earned_date.desc())
    if employee_id is not None:
        stmt = stmt.where(CompOff.employee_id == employee_id)
    rows = list(db.scalars(stmt))
    return [
        CompOffResponse(
            id=r.id,
            employee_id=r.employee_id,
            employee_code=r.employee.employee_code if r.employee else "",
            employee_name=r.employee.full_name if r.employee else "",
            earned_date=r.earned_date,
            used_date=r.used_date,
            expiry_date=r.expiry_date,
            reason=r.reason,
            status=r.status,
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
        for r in rows
    ]


def create_comp_off(db: Session, payload: CompOffCreate, actor_id: int) -> CompOffResponse:
    emp = db.get(Employee, payload.employee_id)
    if emp is None:
        raise NotFoundError("Employee not found")
    co = CompOff(
        employee_id=payload.employee_id,
        earned_date=payload.earned_date,
        expiry_date=payload.expiry_date,
        reason=payload.reason,
        status=CompOffStatus.AVAILABLE,
        approved_by_id=actor_id,
    )
    db.add(co)
    db.commit()
    db.refresh(co)
    return CompOffResponse(
        id=co.id,
        employee_id=co.employee_id,
        employee_code=emp.employee_code,
        employee_name=emp.full_name,
        earned_date=co.earned_date,
        used_date=co.used_date,
        expiry_date=co.expiry_date,
        reason=co.reason,
        status=co.status,
        created_at=co.created_at,
        updated_at=co.updated_at,
    )


def update_comp_off(db: Session, comp_off_id: int, payload: CompOffUpdate) -> CompOffResponse:
    co = db.scalar(select(CompOff).options(joinedload(CompOff.employee)).where(CompOff.id == comp_off_id))
    if co is None:
        raise NotFoundError("Comp-off record not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(co, k, v)
    db.flush()
    if co.used_date:
        _revalidate_draft_rosters_for_dates(db, co.used_date, co.used_date, employee_id=co.employee_id)
    db.commit()
    db.refresh(co)
    return CompOffResponse(
        id=co.id,
        employee_id=co.employee_id,
        employee_code=co.employee.employee_code if co.employee else "",
        employee_name=co.employee.full_name if co.employee else "",
        earned_date=co.earned_date,
        used_date=co.used_date,
        expiry_date=co.expiry_date,
        reason=co.reason,
        status=co.status,
        created_at=co.created_at,
        updated_at=co.updated_at,
    )
