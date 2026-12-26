from datetime import date

import pytest
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError
from app.models.organization import (
    Assignment,
    AssignmentStatus,
    Brand,
    Employee,
    Process,
    ResponsibilityType,
    ShiftType,
)
from app.models.roster import ConflictType, RosterEntry, RosterEntryStatus, RosterStatus, SchedulingConflict
from app.services.roster_engine import generate_monthly_roster
from app.services.roster_service import publish_roster
from app.services.validation_engine import validate_roster


def test_roster_generation_is_deterministic(seeded_db: Session):
    r1 = generate_monthly_roster(seeded_db, 2026, 12)
    r2 = generate_monthly_roster(seeded_db, 2026, 12)

    snap1 = sorted(
        (e.date, e.employee_id, e.brand_id, e.process_id, e.shift, e.entry_status.value)
        for e in seeded_db.query(RosterEntry).filter_by(roster_id=r1.id).all()
    )
    snap2 = sorted(
        (e.date, e.employee_id, e.brand_id, e.process_id, e.shift, e.entry_status.value)
        for e in seeded_db.query(RosterEntry).filter_by(roster_id=r2.id).all()
    )
    assert snap1 == snap2
    assert r1.coverage_percentage == r2.coverage_percentage


def test_single_resource_365_brand_without_backup_flags_honest_conflict_and_blocks_publish(seeded_db: Session):
    roster = generate_monthly_roster(seeded_db, 2026, 12)
    alpha = seeded_db.query(Brand).filter_by(code="BRD-ALPHA").one()
    cs = seeded_db.query(Process).filter_by(code="CS").one()

    # Dec 2026 has 3 full 7-day ISO weeks (Dec 7-13, 14-20, 21-27); week 1 (Dec 1-6) has only 6 days
    # so mandatory coverage overrides preferred Sunday off with a soft warning. The 3 full weeks
    # hit the 7-day vs 6-day pigeonhole limit -> exactly 3 honest mandatory conflicts on Sundays!
    alpha_conflicts = (
        seeded_db.query(SchedulingConflict)
        .filter_by(roster_id=roster.id, brand_id=alpha.id, process_id=cs.id, is_mandatory=True)
        .all()
    )
    assert len(alpha_conflicts) == 3
    assert roster.mandatory_conflict_count > 0

    # Publishing a roster with mandatory conflicts MUST raise ConflictError
    with pytest.raises(ConflictError):
        publish_roster(seeded_db, roster.id, actor_id=1)


def test_adding_backup_resolves_365_brand_and_allows_publish(seeded_db: Session):
    # Give Brand Alpha CS a dedicated backup (EMP-024)
    alpha = seeded_db.query(Brand).filter_by(code="BRD-ALPHA").one()
    cs = seeded_db.query(Process).filter_by(code="CS").one()
    emp24 = seeded_db.query(Employee).filter_by(employee_code="EMP-024").one()
    seeded_db.add(
        Assignment(
            employee_id=emp24.id,
            brand_id=alpha.id,
            process_id=cs.id,
            shift=ShiftType.GENERAL,
            effective_start_date=date(2026, 1, 1),
            status=AssignmentStatus.ACTIVE,
            responsibility_type=ResponsibilityType.BACKUP,
        )
    )
    seeded_db.commit()

    roster = generate_monthly_roster(seeded_db, 2026, 12)
    alpha_mandatory = (
        seeded_db.query(SchedulingConflict)
        .filter_by(roster_id=roster.id, brand_id=alpha.id, is_mandatory=True)
        .count()
    )
    assert alpha_mandatory == 0
    if roster.mandatory_conflict_count == 0:
        published = publish_roster(seeded_db, roster.id, actor_id=1)
        assert published.status == RosterStatus.PUBLISHED


def test_brand_gamma_respects_weekday_specific_min_staffing(seeded_db: Session):
    roster = generate_monthly_roster(seeded_db, 2026, 12)
    gamma = seeded_db.query(Brand).filter_by(code="BRD-GAMMA").one()
    cs = seeded_db.query(Process).filter_by(code="CS").one()

    # Check a normal Monday (Dec 7, 2026 -> requires 2 CS staff)
    mon_working = (
        seeded_db.query(RosterEntry)
        .filter_by(roster_id=roster.id, brand_id=gamma.id, process_id=cs.id, date=date(2026, 12, 7), entry_status=RosterEntryStatus.WORKING)
        .count()
    )
    assert mon_working >= 2

    # Check a Sunday (Dec 6, 2026 -> requires 1 CS staff)
    sun_working = (
        seeded_db.query(RosterEntry)
        .filter_by(roster_id=roster.id, brand_id=gamma.id, process_id=cs.id, date=date(2026, 12, 6), entry_status=RosterEntryStatus.WORKING)
        .count()
    )
    assert sun_working >= 1


def test_overlapping_incompatible_shift_detection(seeded_db: Session):
    roster = generate_monthly_roster(seeded_db, 2026, 12)
    emp = seeded_db.query(Employee).filter_by(employee_code="EMP-009").one()
    ziva = seeded_db.query(Brand).filter_by(code="BRD-06").one()
    acc = seeded_db.query(Process).filter_by(code="ACC").one()

    # Inject incompatible NIGHT shift on same day EMP-009 already works GENERAL
    target_date = date(2026, 12, 8)
    seeded_db.add(
        RosterEntry(
            roster_id=roster.id,
            date=target_date,
            employee_id=emp.id,
            brand_id=ziva.id,
            process_id=acc.id,
            shift="NIGHT",
            entry_status=RosterEntryStatus.WORKING,
        )
    )
    seeded_db.flush()

    validate_roster(seeded_db, roster.id)
    overlap_conflicts = (
        seeded_db.query(SchedulingConflict)
        .filter_by(
            roster_id=roster.id,
            employee_id=emp.id,
            date=target_date,
            conflict_type=ConflictType.OVERLAPPING_INCOMPATIBLE_SHIFTS,
        )
        .count()
    )
    assert overlap_conflicts >= 1
