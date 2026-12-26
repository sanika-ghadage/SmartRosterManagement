from datetime import date

from sqlalchemy.orm import Session

from app.models.calendar import Holiday, OperatingRule
from app.models.organization import Brand, Employee, Process
from app.models.roster import ConflictType, RosterEntry, RosterEntryStatus, SchedulingConflict
from app.services.calendar_utils import get_applicable_holiday_dates, is_rule_operating_on_date, shift_compatible
from app.services.roster_engine import generate_monthly_roster


def test_shift_compatibility_matrix():
    # Same shift compatible (allows single-resource brand specialist covering CS+ACC+NDR in GENERAL)
    assert shift_compatible("GENERAL", "GENERAL") is True
    assert shift_compatible("FLEX", "MORNING") is True
    assert shift_compatible("FLEX", "EVENING") is True
    # Incompatible shifts
    assert shift_compatible("MORNING", "EVENING") is False
    assert shift_compatible("MORNING", "GENERAL") is False
    assert shift_compatible("GENERAL", "NIGHT") is False
    assert shift_compatible("FLEX", "NIGHT") is False


def test_operating_calendars_and_brand_specific_holidays(seeded_db: Session):
    alpha = seeded_db.query(Brand).filter_by(code="BRD-ALPHA").one()
    nyra = seeded_db.query(Brand).filter_by(code="BRD-04").one()
    cs = seeded_db.query(Process).filter_by(code="CS").one()
    acc = seeded_db.query(Process).filter_by(code="ACC").one()
    ndr = seeded_db.query(Process).filter_by(code="NDR").one()

    alpha_cs = seeded_db.query(OperatingRule).filter_by(brand_id=alpha.id, process_id=cs.id).one()
    alpha_acc = seeded_db.query(OperatingRule).filter_by(brand_id=alpha.id, process_id=acc.id).one()
    alpha_ndr = seeded_db.query(OperatingRule).filter_by(brand_id=alpha.id, process_id=ndr.id).one()
    nyra_cs = seeded_db.query(OperatingRule).filter_by(brand_id=nyra.id, process_id=cs.id).one()

    holidays = seeded_db.query(Holiday).all()
    g_dates, b_dates = get_applicable_holiday_dates(holidays)

    christmas = date(2026, 12, 25)  # Friday, Global Holiday
    sunday = date(2026, 12, 20)     # Sunday
    saturday = date(2026, 12, 19)   # Saturday
    brand_hol = date(2026, 12, 31)  # Thursday, Brand-specific to BRD-04 & BRD-08

    # 365-day CS operates on Christmas AND Sunday
    assert is_rule_operating_on_date(alpha_cs, christmas, g_dates, b_dates) is True
    assert is_rule_operating_on_date(alpha_cs, sunday, g_dates, b_dates) is True

    # Mon-Sat ACC operates Saturday, closed Sunday & Christmas
    assert is_rule_operating_on_date(alpha_acc, saturday, g_dates, b_dates) is True
    assert is_rule_operating_on_date(alpha_acc, sunday, g_dates, b_dates) is False
    assert is_rule_operating_on_date(alpha_acc, christmas, g_dates, b_dates) is False

    # Mon-Fri NDR closed Saturday, Sunday & Christmas
    assert is_rule_operating_on_date(alpha_ndr, saturday, g_dates, b_dates) is False
    assert is_rule_operating_on_date(alpha_ndr, christmas, g_dates, b_dates) is False

    # Brand-specific holiday closes Nyra CS (Mon-Sat), NOT Brand Alpha ACC
    assert is_rule_operating_on_date(nyra_cs, brand_hol, g_dates, b_dates) is False
    assert is_rule_operating_on_date(alpha_acc, brand_hol, g_dates, b_dates) is True


def test_only_approved_leave_blocks_allocation_pending_is_warning(seeded_db: Session):
    roster = generate_monthly_roster(seeded_db, 2026, 12)

    # EMP-016 has APPROVED leave Dec 10-11 -> must NOT be WORKING on those dates
    emp16 = seeded_db.query(Employee).filter_by(employee_code="EMP-016").one()
    dec10_working = (
        seeded_db.query(RosterEntry)
        .filter_by(roster_id=roster.id, employee_id=emp16.id, date=date(2026, 12, 10), entry_status=RosterEntryStatus.WORKING)
        .count()
    )
    assert dec10_working == 0
    dec10_leave = (
        seeded_db.query(RosterEntry)
        .filter_by(roster_id=roster.id, employee_id=emp16.id, date=date(2026, 12, 10), entry_status=RosterEntryStatus.LEAVE)
        .count()
    )
    assert dec10_leave == 1

    # EMP-008 has PENDING leave Dec 28-29 -> MUST still be schedulable, with PENDING_LEAVE_RISK warning
    emp8 = seeded_db.query(Employee).filter_by(employee_code="EMP-008").one()
    dec28_working = (
        seeded_db.query(RosterEntry)
        .filter_by(roster_id=roster.id, employee_id=emp8.id, date=date(2026, 12, 28), entry_status=RosterEntryStatus.WORKING)
        .count()
    )
    assert dec28_working >= 1
    pending_warnings = (
        seeded_db.query(SchedulingConflict)
        .filter_by(
            roster_id=roster.id,
            employee_id=emp8.id,
            date=date(2026, 12, 28),
            conflict_type=ConflictType.PENDING_LEAVE_RISK,
            is_mandatory=False,
        )
        .count()
    )
    assert pending_warnings == 1


def test_comp_off_blocks_allocation(seeded_db: Session):
    roster = generate_monthly_roster(seeded_db, 2026, 12)
    emp13 = seeded_db.query(Employee).filter_by(employee_code="EMP-013").one()
    co_entries = (
        seeded_db.query(RosterEntry)
        .filter_by(roster_id=roster.id, employee_id=emp13.id, date=date(2026, 12, 22))
        .all()
    )
    assert all(e.entry_status == RosterEntryStatus.COMP_OFF for e in co_entries)
