from datetime import date

from sqlalchemy.orm import Session

from app.models.calendar import EmployeeAvailability
from app.models.organization import AvailabilityStatus, Brand, Employee, Process
from app.models.roster import RosterEntry, RosterEntryStatus
from app.services.roster_engine import generate_monthly_roster, regenerate_affected_dates
from app.services.validation_engine import recommend_backups


def test_single_resource_unavailability_flags_all_3_processes_and_recommends_backups(seeded_db: Session):
    # Scenario 2, 3 & 4: Brand Alpha (Meera Menon) handles CS, ACC, NDR.
    roster = generate_monthly_roster(seeded_db, 2026, 12)
    meera = seeded_db.query(Employee).filter_by(employee_code="EMP-006").one()
    target_date = date(2026, 12, 16)  # Wednesday — all 3 processes operate!

    # Confirm Meera is covering all 3 processes initially
    working_before = (
        seeded_db.query(RosterEntry)
        .filter_by(roster_id=roster.id, employee_id=meera.id, date=target_date, entry_status=RosterEntryStatus.WORKING)
        .all()
    )
    assert len(working_before) == 3

    # Make Meera unavailable on target_date
    seeded_db.add(
        EmployeeAvailability(
            employee_id=meera.id,
            date=target_date,
            status=AvailabilityStatus.UNAVAILABLE,
            reason="Sudden medical emergency",
        )
    )
    seeded_db.commit()

    # Dry-run affected-date revalidation (must NOT mutate entire month)
    preview = regenerate_affected_dates(
        db=seeded_db,
        roster_id=roster.id,
        dates=[target_date],
        employee_id=meera.id,
        apply_changes=False,
    )
    assert len(preview["impacts"]) == 3
    for imp in preview["impacts"]:
        assert len(imp["recommended_backups"]) > 0

    # Apply partial regeneration (auto-assigns eligible backups and leaves other dates untouched)
    other_date_entry_before = (
        seeded_db.query(RosterEntry)
        .filter_by(roster_id=roster.id, employee_id=meera.id, date=date(2026, 12, 15), entry_status=RosterEntryStatus.WORKING)
        .count()
    )
    applied = regenerate_affected_dates(
        db=seeded_db,
        roster_id=roster.id,
        dates=[target_date],
        employee_id=meera.id,
        apply_changes=True,
        auto_assign_backup=True,
    )
    assert applied["applied"] is True
    # Other days remain untouched
    other_date_entry_after = (
        seeded_db.query(RosterEntry)
        .filter_by(roster_id=roster.id, employee_id=meera.id, date=date(2026, 12, 15), entry_status=RosterEntryStatus.WORKING)
        .count()
    )
    assert other_date_entry_before == other_date_entry_after

    # Meera is now UNAVAILABLE on Dec 16
    meera_dec16 = (
        seeded_db.query(RosterEntry)
        .filter_by(roster_id=roster.id, employee_id=meera.id, date=target_date, entry_status=RosterEntryStatus.UNAVAILABLE)
        .count()
    )
    assert meera_dec16 == 1


def test_multi_resource_brand_maintains_coverage_when_one_employee_unavailable(seeded_db: Session):
    # Scenario 5: Brand Gamma CS has 3 assigned employees (EMP-020, EMP-021, EMP-022) and min 2 Mon-Fri
    roster = generate_monthly_roster(seeded_db, 2026, 12)
    gamma = seeded_db.query(Brand).filter_by(code="BRD-GAMMA").one()
    cs = seeded_db.query(Process).filter_by(code="CS").one()
    emp20 = seeded_db.query(Employee).filter_by(employee_code="EMP-020").one()
    target_date = date(2026, 12, 15)  # Tuesday

    seeded_db.add(
        EmployeeAvailability(
            employee_id=emp20.id,
            date=target_date,
            status=AvailabilityStatus.UNAVAILABLE,
            reason="Personal emergency",
        )
    )
    seeded_db.commit()

    res = regenerate_affected_dates(
        db=seeded_db,
        roster_id=roster.id,
        dates=[target_date],
        employee_id=emp20.id,
        apply_changes=True,
        auto_assign_backup=True,
    )
    gamma_imp = next(i for i in res["impacts"] if i["brand_id"] == gamma.id and i["process_id"] == cs.id)
    assert gamma_imp["covered_after"] >= gamma_imp["required_staffing"]
    assert gamma_imp["gap"] == 0


def test_backup_recommendations_exclude_unavailable_employees(seeded_db: Session):
    roster = generate_monthly_roster(seeded_db, 2026, 12)
    alpha = seeded_db.query(Brand).filter_by(code="BRD-ALPHA").one()
    cs = seeded_db.query(Process).filter_by(code="CS").one()
    emp24 = seeded_db.query(Employee).filter_by(employee_code="EMP-024").one()
    target_date = date(2026, 12, 16)

    seeded_db.add(
        EmployeeAvailability(
            employee_id=emp24.id,
            date=target_date,
            status=AvailabilityStatus.UNAVAILABLE,
        )
    )
    seeded_db.commit()

    recs = recommend_backups(seeded_db, roster.id, target_date, alpha.id, cs.id)
    assert all(r.employee_id != emp24.id for r in recs)


def test_dry_run_preview_simulates_unavailability_without_prior_override(seeded_db: Session):
    # Regression test: calling regenerate_affected_dates with apply_changes=False BEFORE
    # saving an EmployeeAvailability override must still simulate removing employee_id
    # and report all 3 Brand Alpha gaps + ranked backup recommendations.
    roster = generate_monthly_roster(seeded_db, 2026, 12)
    meera = seeded_db.query(Employee).filter_by(employee_code="EMP-006").one()
    target_date = date(2026, 12, 16)

    preview = regenerate_affected_dates(
        db=seeded_db,
        roster_id=roster.id,
        dates=[target_date],
        employee_id=meera.id,
        apply_changes=False,
    )
    assert preview["applied"] is False
    assert len(preview["impacts"]) == 3
    for imp in preview["impacts"]:
        assert imp["covered_before"] == 1
        assert imp["covered_after"] == 0
        assert imp["gap"] == 1
        assert len(imp["recommended_backups"]) > 0
    assert preview["coverage_after"] < preview["coverage_before"]
    assert preview["mandatory_conflicts_after"] == preview["mandatory_conflicts_before"] + 3
