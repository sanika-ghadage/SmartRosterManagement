"""Service layer for roster lifecycle, manual editing with impact preview, conflicts, and change logs."""

from datetime import date, datetime, timezone
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.models.organization import Brand, Employee, Process
from app.models.roster import (
    ConflictResolutionStatus,
    ConflictSeverity,
    Roster,
    RosterChangeLog,
    RosterEntry,
    RosterEntrySource,
    RosterEntryStatus,
    RosterStatus,
    SchedulingConflict,
)
from app.models.user import User
from app.schemas.roster import (
    ConflictResolveRequest,
    ConflictResponse,
    RosterChangeLogResponse,
    RosterDetailResponse,
    RosterEntryCreateRequest,
    RosterEntryResponse,
    RosterEntryUpdateRequest,
    RosterSummaryResponse,
    RosterUpdateRequest,
)
from app.services.validation_engine import validate_roster


def _load_lookups(db: Session) -> dict:
    employees = {
        e.id: e
        for e in db.scalars(select(Employee).options(joinedload(Employee.pod)))
    }
    brands = {b.id: b for b in db.scalars(select(Brand))}
    processes = {p.id: p for p in db.scalars(select(Process))}
    users = {u.id: u for u in db.scalars(select(User))}
    return {"employees": employees, "brands": brands, "processes": processes, "users": users}


def serialize_entry(entry: RosterEntry, lookups: dict) -> RosterEntryResponse:
    emp = lookups["employees"].get(entry.employee_id)
    brand = lookups["brands"].get(entry.brand_id) if entry.brand_id else None
    proc = lookups["processes"].get(entry.process_id) if entry.process_id else None
    return RosterEntryResponse(
        id=entry.id,
        roster_id=entry.roster_id,
        date=entry.date,
        employee_id=entry.employee_id,
        employee_code=emp.employee_code if emp else "",
        employee_name=emp.full_name if emp else "",
        pod_id=emp.pod_id if emp else None,
        pod_name=emp.pod.name if (emp and emp.pod) else None,
        brand_id=entry.brand_id,
        brand_code=brand.code if brand else None,
        brand_name=brand.name if brand else None,
        process_id=entry.process_id,
        process_code=proc.code if proc else None,
        process_name=proc.name if proc else None,
        shift=entry.shift,
        entry_status=entry.entry_status,
        source=entry.source,
        notes=entry.notes,
    )


def serialize_conflict(c: SchedulingConflict, lookups: dict) -> ConflictResponse:
    emp = lookups["employees"].get(c.employee_id) if c.employee_id else None
    brand = lookups["brands"].get(c.brand_id) if c.brand_id else None
    proc = lookups["processes"].get(c.process_id) if c.process_id else None
    return ConflictResponse(
        id=c.id,
        roster_id=c.roster_id,
        date=c.date,
        brand_id=c.brand_id,
        brand_code=brand.code if brand else None,
        brand_name=brand.name if brand else None,
        process_id=c.process_id,
        process_code=proc.code if proc else None,
        process_name=proc.name if proc else None,
        employee_id=c.employee_id,
        employee_code=emp.employee_code if emp else None,
        employee_name=emp.full_name if emp else None,
        conflict_type=c.conflict_type,
        severity=c.severity,
        is_mandatory=c.is_mandatory,
        description=c.description,
        suggested_resolution=c.suggested_resolution,
        resolution_status=c.resolution_status,
        resolution_notes=c.resolution_notes,
        resolved_by_id=c.resolved_by_id,
        resolved_at=c.resolved_at,
        created_at=c.created_at,
    )


def serialize_change_log(log: RosterChangeLog, lookups: dict) -> RosterChangeLogResponse:
    actor = lookups["users"].get(log.actor_id) if log.actor_id else None
    emp = lookups["employees"].get(log.employee_id) if log.employee_id else None
    return RosterChangeLogResponse(
        id=log.id,
        roster_id=log.roster_id,
        actor_name=actor.full_name if actor else "System",
        action=log.action,
        entry_date=log.entry_date,
        employee_name=emp.full_name if emp else None,
        previous_value=log.previous_value,
        new_value=log.new_value,
        summary=log.summary,
        created_at=log.created_at,
    )


def list_rosters(
    db: Session,
    year: Optional[int] = None,
    month: Optional[int] = None,
    status: Optional[RosterStatus] = None,
) -> List[RosterSummaryResponse]:
    stmt = select(Roster).order_by(Roster.year.desc(), Roster.month.desc(), Roster.version.desc())
    if year is not None:
        stmt = stmt.where(Roster.year == year)
    if month is not None:
        stmt = stmt.where(Roster.month == month)
    if status is not None:
        stmt = stmt.where(Roster.status == status)
    return [RosterSummaryResponse.model_validate(r) for r in db.scalars(stmt)]


def get_roster_detail(
    db: Session,
    roster_id: int,
    pod_id: Optional[int] = None,
    brand_id: Optional[int] = None,
    process_id: Optional[int] = None,
    employee_id: Optional[int] = None,
    entry_status: Optional[RosterEntryStatus] = None,
) -> RosterDetailResponse:
    roster = db.get(Roster, roster_id)
    if roster is None:
        raise NotFoundError("Roster not found")
    lookups = _load_lookups(db)

    entry_stmt = (
        select(RosterEntry)
        .where(RosterEntry.roster_id == roster_id)
        .order_by(RosterEntry.date, RosterEntry.employee_id, RosterEntry.brand_id)
    )
    if brand_id is not None:
        entry_stmt = entry_stmt.where(RosterEntry.brand_id == brand_id)
    if process_id is not None:
        entry_stmt = entry_stmt.where(RosterEntry.process_id == process_id)
    if employee_id is not None:
        entry_stmt = entry_stmt.where(RosterEntry.employee_id == employee_id)
    if entry_status is not None:
        entry_stmt = entry_stmt.where(RosterEntry.entry_status == entry_status)

    entries = list(db.scalars(entry_stmt))
    if pod_id is not None:
        entries = [
            e for e in entries if lookups["employees"].get(e.employee_id) and lookups["employees"][e.employee_id].pod_id == pod_id
        ]

    conflicts = list(
        db.scalars(
            select(SchedulingConflict)
            .where(SchedulingConflict.roster_id == roster_id)
            .order_by(SchedulingConflict.is_mandatory.desc(), SchedulingConflict.date, SchedulingConflict.id)
        )
    )
    logs = list(
        db.scalars(
            select(RosterChangeLog)
            .where(RosterChangeLog.roster_id == roster_id)
            .order_by(RosterChangeLog.created_at.desc())
            .limit(100)
        )
    )

    return RosterDetailResponse(
        **RosterSummaryResponse.model_validate(roster).model_dump(),
        entries=[serialize_entry(e, lookups) for e in entries],
        conflicts=[serialize_conflict(c, lookups) for c in conflicts],
        change_logs=[serialize_change_log(log_item, lookups) for log_item in logs],
    )


def update_roster_meta(db: Session, roster_id: int, payload: RosterUpdateRequest, actor_id: int) -> RosterSummaryResponse:
    roster = db.get(Roster, roster_id)
    if roster is None:
        raise NotFoundError("Roster not found")
    data = payload.model_dump(exclude_unset=True)
    if data.get("status") == RosterStatus.PUBLISHED:
        return publish_roster(db, roster_id, actor_id)
    if data.get("status") == RosterStatus.VALIDATED and roster.mandatory_conflict_count > 0:
        raise ConflictError("Cannot mark roster as VALIDATED while open mandatory conflicts exist")

    for k, v in data.items():
        setattr(roster, k, v)
    db.commit()
    db.refresh(roster)
    return RosterSummaryResponse.model_validate(roster)


def validate_roster_action(db: Session, roster_id: int, actor_id: int) -> dict:
    roster = db.get(Roster, roster_id)
    if roster is None:
        raise NotFoundError("Roster not found")
    result = validate_roster(db, roster_id)
    if result["mandatory_conflict_count"] == 0 and roster.status == RosterStatus.DRAFT:
        roster.status = RosterStatus.VALIDATED
    db.add(
        RosterChangeLog(
            roster_id=roster_id,
            actor_id=actor_id,
            action="VALIDATE_ROSTER",
            summary=(
                f"Validated roster: {roster.coverage_percentage}% coverage, "
                f"{result['mandatory_conflict_count']} mandatory conflict(s), "
                f"{result['warning_count']} warning(s)."
            ),
        )
    )
    db.commit()
    db.refresh(roster)
    return {
        "roster": RosterSummaryResponse.model_validate(roster),
        **result,
    }


def publish_roster(db: Session, roster_id: int, actor_id: int) -> RosterSummaryResponse:
    roster = db.get(Roster, roster_id)
    if roster is None:
        raise NotFoundError("Roster not found")
    # Re-run validation immediately before publishing to guarantee freshness
    result = validate_roster(db, roster_id)
    if result["mandatory_conflict_count"] > 0:
        db.commit()
        raise ConflictError(
            f"Cannot publish roster with {result['mandatory_conflict_count']} open mandatory conflict(s). "
            "Resolve all mandatory conflicts and coverage gaps before publishing.",
            details={"mandatory_conflict_count": result["mandatory_conflict_count"]},
        )

    # Archive any previously published version for the same month/year
    for prev in db.scalars(
        select(Roster).where(
            Roster.year == roster.year,
            Roster.month == roster.month,
            Roster.status == RosterStatus.PUBLISHED,
            Roster.id != roster.id,
        )
    ):
        prev.status = RosterStatus.ARCHIVED

    roster.status = RosterStatus.PUBLISHED
    roster.published_at = datetime.now(timezone.utc)
    roster.published_by_id = actor_id
    db.add(
        RosterChangeLog(
            roster_id=roster_id,
            actor_id=actor_id,
            action="PUBLISH_ROSTER",
            summary=f"Published roster '{roster.name}' with {roster.coverage_percentage}% coverage and 0 mandatory conflicts.",
        )
    )
    db.commit()
    db.refresh(roster)
    return RosterSummaryResponse.model_validate(roster)


def _snapshot_entry(entry: RosterEntry) -> dict:
    return {
        "id": entry.id,
        "date": entry.date.isoformat(),
        "employee_id": entry.employee_id,
        "brand_id": entry.brand_id,
        "process_id": entry.process_id,
        "shift": entry.shift,
        "entry_status": entry.entry_status.value,
        "notes": entry.notes,
    }


def _conflict_sig(c: SchedulingConflict) -> tuple:
    return (c.date, c.brand_id, c.process_id, c.employee_id, c.conflict_type)


def add_manual_entry(
    db: Session,
    roster_id: int,
    payload: RosterEntryCreateRequest,
    actor_id: int,
) -> dict:
    roster = db.get(Roster, roster_id)
    if roster is None:
        raise NotFoundError("Roster not found")
    if payload.date.year != roster.year or payload.date.month != roster.month:
        raise ValidationDomainError("Entry date must fall inside the roster's month and year")
    if not db.get(Employee, payload.employee_id):
        raise NotFoundError("Employee not found")

    cov_before = roster.coverage_percentage
    mand_before = roster.mandatory_conflict_count
    before_sigs = {
        _conflict_sig(c)
        for c in db.scalars(select(SchedulingConflict).where(SchedulingConflict.roster_id == roster_id))
    }

    new_entry = RosterEntry(
        roster_id=roster_id,
        date=payload.date,
        employee_id=payload.employee_id,
        brand_id=payload.brand_id if payload.entry_status == RosterEntryStatus.WORKING else None,
        process_id=payload.process_id if payload.entry_status == RosterEntryStatus.WORKING else None,
        shift="OFF" if payload.entry_status != RosterEntryStatus.WORKING else payload.shift.upper(),
        entry_status=payload.entry_status,
        source=RosterEntrySource.MANUAL,
        notes=payload.notes,
    )
    db.add(new_entry)
    db.flush()

    validate_roster(db, roster_id)
    after_conflicts = list(db.scalars(select(SchedulingConflict).where(SchedulingConflict.roster_id == roster_id)))
    after_sigs = {_conflict_sig(c) for c in after_conflicts}
    lookups = _load_lookups(db)
    newly_created = [serialize_conflict(c, lookups) for c in after_conflicts if _conflict_sig(c) not in before_sigs]
    resolved_count = len(before_sigs - after_sigs)

    result = {
        "dry_run": payload.dry_run,
        "previous_entry": None,
        "new_entry": _snapshot_entry(new_entry),
        "coverage_before": cov_before,
        "coverage_after": roster.coverage_percentage,
        "mandatory_conflicts_before": mand_before,
        "mandatory_conflicts_after": roster.mandatory_conflict_count,
        "newly_created_conflicts": newly_created,
        "resolved_conflicts_count": resolved_count,
        "saved_entry": None if payload.dry_run else serialize_entry(new_entry, lookups),
        "roster_status": roster.status,
    }

    if payload.dry_run:
        db.rollback()
        return result

    if roster.mandatory_conflict_count > 0 and roster.status in (RosterStatus.VALIDATED, RosterStatus.PUBLISHED):
        roster.status = RosterStatus.DRAFT

    db.add(
        RosterChangeLog(
            roster_id=roster_id,
            actor_id=actor_id,
            action="MANUAL_ADD_ENTRY",
            entry_date=payload.date,
            employee_id=payload.employee_id,
            new_value=_snapshot_entry(new_entry),
            summary=(
                f"Manually added {payload.entry_status.value} entry on {payload.date.isoformat()}; "
                f"coverage {cov_before}% -> {roster.coverage_percentage}%, "
                f"mandatory conflicts {mand_before} -> {roster.mandatory_conflict_count}."
            ),
        )
    )
    db.commit()
    result["roster_status"] = roster.status
    return result


def update_manual_entry(
    db: Session,
    roster_id: int,
    entry_id: int,
    payload: RosterEntryUpdateRequest,
    actor_id: int,
) -> dict:
    roster = db.get(Roster, roster_id)
    if roster is None:
        raise NotFoundError("Roster not found")
    entry = db.get(RosterEntry, entry_id)
    if entry is None or entry.roster_id != roster_id:
        raise NotFoundError("Roster entry not found")

    prev_snap = _snapshot_entry(entry)
    cov_before = roster.coverage_percentage
    mand_before = roster.mandatory_conflict_count
    before_sigs = {
        _conflict_sig(c)
        for c in db.scalars(select(SchedulingConflict).where(SchedulingConflict.roster_id == roster_id))
    }

    data = payload.model_dump(exclude_unset=True, exclude={"dry_run"})
    for k, v in data.items():
        setattr(entry, k, v)
    if entry.entry_status != RosterEntryStatus.WORKING:
        entry.brand_id = None
        entry.process_id = None
        entry.shift = "OFF"
    else:
        entry.shift = (entry.shift or "GENERAL").upper()
    entry.source = RosterEntrySource.MANUAL
    db.flush()

    validate_roster(db, roster_id)
    after_conflicts = list(db.scalars(select(SchedulingConflict).where(SchedulingConflict.roster_id == roster_id)))
    after_sigs = {_conflict_sig(c) for c in after_conflicts}
    lookups = _load_lookups(db)
    newly_created = [serialize_conflict(c, lookups) for c in after_conflicts if _conflict_sig(c) not in before_sigs]
    resolved_count = len(before_sigs - after_sigs)

    result = {
        "dry_run": payload.dry_run,
        "previous_entry": prev_snap,
        "new_entry": _snapshot_entry(entry),
        "coverage_before": cov_before,
        "coverage_after": roster.coverage_percentage,
        "mandatory_conflicts_before": mand_before,
        "mandatory_conflicts_after": roster.mandatory_conflict_count,
        "newly_created_conflicts": newly_created,
        "resolved_conflicts_count": resolved_count,
        "saved_entry": None if payload.dry_run else serialize_entry(entry, lookups),
        "roster_status": roster.status,
    }

    if payload.dry_run:
        db.rollback()
        return result

    if roster.mandatory_conflict_count > 0 and roster.status in (RosterStatus.VALIDATED, RosterStatus.PUBLISHED):
        roster.status = RosterStatus.DRAFT

    db.add(
        RosterChangeLog(
            roster_id=roster_id,
            actor_id=actor_id,
            action="MANUAL_EDIT_ENTRY",
            entry_date=entry.date,
            employee_id=entry.employee_id,
            previous_value=prev_snap,
            new_value=_snapshot_entry(entry),
            summary=(
                f"Manually edited entry #{entry.id} on {entry.date.isoformat()}; "
                f"coverage {cov_before}% -> {roster.coverage_percentage}%, "
                f"mandatory conflicts {mand_before} -> {roster.mandatory_conflict_count}."
            ),
        )
    )
    db.commit()
    result["roster_status"] = roster.status
    return result


def delete_manual_entry(db: Session, roster_id: int, entry_id: int, actor_id: int) -> dict:
    roster = db.get(Roster, roster_id)
    if roster is None:
        raise NotFoundError("Roster not found")
    entry = db.get(RosterEntry, entry_id)
    if entry is None or entry.roster_id != roster_id:
        raise NotFoundError("Roster entry not found")

    prev_snap = _snapshot_entry(entry)
    cov_before = roster.coverage_percentage
    mand_before = roster.mandatory_conflict_count
    db.delete(entry)
    db.flush()

    validate_roster(db, roster_id)
    if roster.mandatory_conflict_count > 0 and roster.status in (RosterStatus.VALIDATED, RosterStatus.PUBLISHED):
        roster.status = RosterStatus.DRAFT

    db.add(
        RosterChangeLog(
            roster_id=roster_id,
            actor_id=actor_id,
            action="MANUAL_DELETE_ENTRY",
            entry_date=date.fromisoformat(prev_snap["date"]),
            employee_id=prev_snap["employee_id"],
            previous_value=prev_snap,
            summary=(
                f"Removed roster entry #{prev_snap['id']} on {prev_snap['date']}; "
                f"coverage {cov_before}% -> {roster.coverage_percentage}%, "
                f"mandatory conflicts {mand_before} -> {roster.mandatory_conflict_count}."
            ),
        )
    )
    db.commit()
    return {
        "deleted_entry": prev_snap,
        "coverage_before": cov_before,
        "coverage_after": roster.coverage_percentage,
        "mandatory_conflicts_after": roster.mandatory_conflict_count,
        "roster_status": roster.status.value,
    }


# ---------- Conflicts ----------
def list_conflicts(
    db: Session,
    roster_id: Optional[int] = None,
    severity: Optional[ConflictSeverity] = None,
    resolution_status: Optional[ConflictResolutionStatus] = None,
    brand_id: Optional[int] = None,
    is_mandatory: Optional[bool] = None,
) -> List[ConflictResponse]:
    stmt = select(SchedulingConflict).order_by(
        SchedulingConflict.is_mandatory.desc(),
        SchedulingConflict.date.asc(),
        SchedulingConflict.id.asc(),
    )
    if roster_id is not None:
        stmt = stmt.where(SchedulingConflict.roster_id == roster_id)
    if severity is not None:
        stmt = stmt.where(SchedulingConflict.severity == severity)
    if resolution_status is not None:
        stmt = stmt.where(SchedulingConflict.resolution_status == resolution_status)
    if brand_id is not None:
        stmt = stmt.where(SchedulingConflict.brand_id == brand_id)
    if is_mandatory is not None:
        stmt = stmt.where(SchedulingConflict.is_mandatory.is_(is_mandatory))

    lookups = _load_lookups(db)
    return [serialize_conflict(c, lookups) for c in db.scalars(stmt)]


def get_conflict(db: Session, conflict_id: int) -> ConflictResponse:
    conflict = db.get(SchedulingConflict, conflict_id)
    if conflict is None:
        raise NotFoundError("Conflict not found")
    return serialize_conflict(conflict, _load_lookups(db))


def resolve_conflict(
    db: Session,
    conflict_id: int,
    payload: ConflictResolveRequest,
    actor_id: int,
) -> ConflictResponse:
    conflict = db.get(SchedulingConflict, conflict_id)
    if conflict is None:
        raise NotFoundError("Conflict not found")
    conflict.resolution_status = payload.resolution_status
    conflict.resolution_notes = payload.resolution_notes
    conflict.resolved_by_id = actor_id
    conflict.resolved_at = datetime.now(timezone.utc)
    db.flush()

    # Recompute open conflict counters on roster without wiping manual resolution notes
    roster = db.get(Roster, conflict.roster_id)
    if roster:
        all_c = list(db.scalars(select(SchedulingConflict).where(SchedulingConflict.roster_id == roster.id)))
        roster.mandatory_conflict_count = sum(
            1 for c in all_c if c.is_mandatory and c.resolution_status == ConflictResolutionStatus.OPEN
        )
        roster.warning_count = sum(
            1 for c in all_c if not c.is_mandatory and c.resolution_status == ConflictResolutionStatus.OPEN
        )
        db.add(
            RosterChangeLog(
                roster_id=roster.id,
                actor_id=actor_id,
                action="RESOLVE_CONFLICT",
                entry_date=conflict.date,
                employee_id=conflict.employee_id,
                summary=f"Marked conflict #{conflict.id} ({conflict.conflict_type.value}) as {payload.resolution_status.value}.",
            )
        )
    db.commit()
    db.refresh(conflict)
    return serialize_conflict(conflict, _load_lookups(db))
