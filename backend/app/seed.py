"""Idempotent seed script for Smart Roster Management System.

Populates a realistic fictional Indian D2C operations dataset:
- 5 Pods & 5 Pod Leads (non-duplicated employees)
- 32 Employees (pod leads, single-resource specialists, multi-resource teams, cross-trained backups)
- 4 Operational Processes (CS, ACC, RET, NDR)
- 12 D2C Brands (10 single-resource = 83%, 2 multi-resource = 17%)
- Distinct brand-process operating calendars (365-day, Mon-Sat excl. holidays, Mon-Fri excl. holidays, day-specific min staffing)
- Global & brand-specific public holidays (2026 & 2027)
- Approved, pending, rejected, and cancelled leaves + comp-offs
- 3 role-based demo login accounts (Admin, Operations Manager, Pod Lead)
- Initial monthly roster generated via the real deterministic roster engine
"""

import logging
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.core.security import hash_password
from app.database import SessionLocal
from app.models.calendar import (
    CompOff,
    CompOffStatus,
    Holiday,
    HolidayType,
    LeaveRequest,
    LeaveStatus,
    LeaveType,
    OperatingRule,
    WeeklyOffPattern,
    WeeklyOffRule,
)
from app.models.organization import (
    Assignment,
    AssignmentStatus,
    AvailabilityStatus,
    Brand,
    CalendarType,
    Employee,
    EmployeeProcessSkill,
    EmploymentType,
    Pod,
    Process,
    ResponsibilityType,
    ShiftType,
)
from app.models.roster import Roster
from app.models.user import User, UserRole
from app.services.calendar_utils import resolve_default_weekdays
from app.services.roster_engine import generate_monthly_roster

logger = logging.getLogger("smart_roster.seed")


def seed_database(db: Session | None = None, generate_initial_roster: bool = True) -> dict:
    owns_session = db is None
    if db is None:
        db = SessionLocal()

    try:
        # Check idempotency via users/pods count
        if db.scalar(select(User.id).limit(1)) is not None:
            logger.info("Database already seeded — skipping seed.")
            return {"seeded": False, "message": "Database already contains data"}

        logger.info("Seeding Smart Roster Management System dataset...")

        # ---------- 1. Processes ----------
        process_defs = [
            (
                "CS",
                "Customer Support",
                "Inbound chat, email, voice, and ticket resolution for D2C customers.",
                CalendarType.DAYS_365,
                1,
                ShiftType.GENERAL,
                ["Omnichannel Support", "Freshdesk/Zendesk", "SLA Management"],
            ),
            (
                "ACC",
                "Abandoned Cart Conversions",
                "Outbound WhatsApp/call follow-ups to recover high-intent abandoned checkouts.",
                CalendarType.MON_SAT_NO_HOLIDAYS,
                1,
                ShiftType.GENERAL,
                ["Sales Persuasion", "Shopify CRM", "WhatsApp Outreach"],
            ),
            (
                "RET",
                "Retention",
                "Repeat-purchase campaigns, VIP customer care, and subscription churn recovery.",
                CalendarType.MON_FRI_NO_HOLIDAYS,
                1,
                ShiftType.GENERAL,
                ["Lifecycle Marketing", "Cohort Analysis", "Customer Success"],
            ),
            (
                "NDR",
                "Non-Delivery Report Management",
                "Courier coordination, fake-attempt verification, and RTO reduction workflows.",
                CalendarType.MON_SAT_NO_HOLIDAYS,
                1,
                ShiftType.GENERAL,
                ["Logistics Ops", "Shiprocket/Delhivery", "Escalation Handling"],
            ),
        ]
        processes: dict[str, Process] = {}
        for code, name, desc, cal_type, min_staff, shift, skills in process_defs:
            proc = Process(
                code=code,
                name=name,
                description=desc,
                default_calendar_type=cal_type,
                default_min_staffing=min_staff,
                default_shift=shift,
                required_skills=skills,
                is_active=True,
            )
            db.add(proc)
            processes[code] = proc
        db.flush()

        # ---------- 2. Pods ----------
        pod_defs = [
            ("POD-01", "Aura Support Pod", "Handles flagship beauty, skincare, and botanical D2C brands."),
            ("POD-02", "Pulse Commerce Pod", "Focuses on high-volume food, beverage, and nutrition brands."),
            ("POD-03", "Nova Retention Pod", "Specializes in fashion, apparel, and lifestyle accounts."),
            ("POD-04", "Zenith Operations Pod", "Manages home, decor, and petcare D2C operations."),
            ("POD-05", "Vertex Growth Pod", "Cross-trained specialist and surge-backup operations pod."),
        ]
        pods: dict[str, Pod] = {}
        for code, name, desc in pod_defs:
            pod = Pod(code=code, name=name, description=desc, is_active=True)
            db.add(pod)
            pods[code] = pod
        db.flush()

        # ---------- 3. Employees (32 fictional Indian employees) ----------
        # Format: (code, name, email, phone, designation, pod_code, pref_off, max_day, max_week, skill_codes, is_lead)
        emp_defs = [
            # 5 Pod Leads
            ("EMP-001", "Aarav Sharma", "aarav.sharma@smartroster.app", "+91 98201 10001", "Pod Lead - CX", "POD-01", 6, 3, 6, ["CS", "ACC", "RET", "NDR"], True),
            ("EMP-002", "Priya Nair", "priya.nair@smartroster.app", "+91 98201 10002", "Pod Lead - Commerce", "POD-02", 6, 3, 6, ["CS", "ACC", "RET", "NDR"], True),
            ("EMP-003", "Rohan Kulkarni", "rohan.kulkarni@smartroster.app", "+91 98201 10003", "Pod Lead - Retention", "POD-03", 6, 3, 6, ["CS", "ACC", "RET", "NDR"], True),
            ("EMP-004", "Ananya Iyer", "ananya.iyer@smartroster.app", "+91 98201 10004", "Pod Lead - Operations", "POD-04", 6, 3, 6, ["CS", "ACC", "RET", "NDR"], True),
            ("EMP-005", "Vikram Deshmukh", "vikram.deshmukh@smartroster.app", "+91 98201 10005", "Pod Lead - Growth Backup", "POD-05", 5, 3, 6, ["CS", "ACC", "RET", "NDR"], True),
            # 10 Single-Resource Brand Specialists
            ("EMP-006", "Meera Menon", "meera.menon@smartroster.app", "+91 98201 10006", "Dedicated Brand Specialist", "POD-01", 6, 3, 6, ["CS", "ACC", "NDR"], False),
            ("EMP-007", "Karan Malhotra", "karan.malhotra@smartroster.app", "+91 98201 10007", "Dedicated Brand Specialist", "POD-03", 6, 3, 6, ["CS", "ACC", "NDR"], False),
            ("EMP-008", "Riya Chatterjee", "riya.chatterjee@smartroster.app", "+91 98201 10008", "Dedicated Brand Specialist", "POD-01", 6, 3, 6, ["CS", "ACC", "RET"], False),
            ("EMP-009", "Aditya Patil", "aditya.patil@smartroster.app", "+91 98201 10009", "Dedicated Brand Specialist", "POD-04", 6, 3, 6, ["CS", "NDR"], False),
            ("EMP-010", "Sneha Krishnan", "sneha.krishnan@smartroster.app", "+91 98201 10010", "Dedicated Brand Specialist", "POD-02", 6, 3, 6, ["CS", "ACC", "NDR"], False),
            ("EMP-011", "Manish Tiwari", "manish.tiwari@smartroster.app", "+91 98201 10011", "Dedicated Brand Specialist", "POD-03", 6, 3, 6, ["CS", "ACC"], False),
            ("EMP-012", "Pooja Saxena", "pooja.saxena@smartroster.app", "+91 98201 10012", "Dedicated Brand Specialist", "POD-04", 6, 3, 6, ["CS", "NDR", "RET"], False),
            ("EMP-013", "Harshvardhan Joshi", "harsh.joshi@smartroster.app", "+91 98201 10013", "Dedicated Brand Specialist", "POD-02", 6, 3, 6, ["CS", "ACC", "NDR"], False),
            ("EMP-014", "Shruti Bhatia", "shruti.bhatia@smartroster.app", "+91 98201 10014", "Dedicated Brand Specialist", "POD-03", 6, 3, 6, ["CS", "ACC", "RET"], False),
            ("EMP-015", "Nikhil Bansal", "nikhil.bansal@smartroster.app", "+91 98201 10015", "Dedicated Brand Specialist", "POD-04", 6, 3, 6, ["CS", "NDR"], False),
            # 4 Multi-Resource Team Members — Brand Beta (VedaGlow Skincare)
            ("EMP-016", "Kabir Verma", "kabir.verma@smartroster.app", "+91 98201 10016", "Senior CS Executive", "POD-01", 1, 2, 6, ["CS", "ACC"], False),
            ("EMP-017", "Ishita Gupta", "ishita.gupta@smartroster.app", "+91 98201 10017", "ACC Conversion Specialist", "POD-01", 6, 2, 6, ["ACC", "CS"], False),
            ("EMP-018", "Siddharth Rao", "siddharth.rao@smartroster.app", "+91 98201 10018", "NDR Ops Specialist", "POD-01", 6, 2, 6, ["NDR", "CS"], False),
            ("EMP-019", "Neha Joshi", "neha.joshi@smartroster.app", "+91 98201 10019", "Cross-Process Specialist", "POD-01", 2, 3, 6, ["CS", "ACC", "NDR"], False),
            # 4 Multi-Resource Team Members — Brand Gamma (UrbanChai Foods)
            ("EMP-020", "Arjun Reddy", "arjun.reddy@smartroster.app", "+91 98201 10020", "Senior CS Executive", "POD-02", 6, 2, 6, ["CS", "RET"], False),
            ("EMP-021", "Divya Menon", "divya.menon@smartroster.app", "+91 98201 10021", "CS Executive", "POD-02", 5, 2, 6, ["CS"], False),
            ("EMP-022", "Varun Kapoor", "varun.kapoor@smartroster.app", "+91 98201 10022", "CS Backup Associate", "POD-02", 0, 2, 6, ["CS", "ACC"], False),
            ("EMP-023", "Tanvi Deshpande", "tanvi.deshpande@smartroster.app", "+91 98201 10023", "Retention Specialist", "POD-02", 6, 2, 6, ["RET", "CS"], False),
            # 9 Cross-Trained Floaters / Backup Associates (POD-05 & pods)
            ("EMP-024", "Akash Mehta", "akash.mehta@smartroster.app", "+91 98201 10024", "Backup CX Associate", "POD-05", 3, 4, 6, ["CS", "ACC", "NDR"], False),
            ("EMP-025", "Kriti Sengupta", "kriti.sengupta@smartroster.app", "+91 98201 10025", "Backup CX Associate", "POD-05", 4, 4, 6, ["CS", "ACC", "RET"], False),
            ("EMP-026", "Devika Nair", "devika.nair@smartroster.app", "+91 98201 10026", "Backup Ops Associate", "POD-05", 2, 4, 6, ["CS", "ACC", "NDR"], False),
            ("EMP-027", "Pranav Gokhale", "pranav.gokhale@smartroster.app", "+91 98201 10027", "Backup Ops Associate", "POD-05", 1, 4, 6, ["CS", "NDR", "RET"], False),
            ("EMP-028", "Aishwarya Rao", "aishwarya.rao@smartroster.app", "+91 98201 10028", "Backup CX Associate", "POD-05", 0, 4, 6, ["CS", "ACC", "RET", "NDR"], False),
            ("EMP-029", "Yashwant Sinha", "yashwant.sinha@smartroster.app", "+91 98201 10029", "Weekend Support Specialist", "POD-05", 2, 4, 6, ["CS", "ACC", "NDR"], False),
            ("EMP-030", "Nandini Pillai", "nandini.pillai@smartroster.app", "+91 98201 10030", "Backup CX Associate", "POD-03", 3, 3, 6, ["CS", "ACC", "RET", "NDR"], False),
            ("EMP-031", "Sameer Khan", "sameer.khan@smartroster.app", "+91 98201 10031", "Logistics & NDR Associate", "POD-04", 1, 3, 6, ["CS", "NDR", "ACC"], False),
            ("EMP-032", "Bhavna Agarwal", "bhavna.agarwal@smartroster.app", "+91 98201 10032", "Retention & CS Associate", "POD-05", 4, 3, 6, ["CS", "RET", "ACC"], False),
        ]

        employees: dict[str, Employee] = {}
        joining = date(2025, 4, 1)
        for idx, (code, name, email, phone, desig, pod_code, pref_off, max_day, max_week, skill_codes, is_lead) in enumerate(emp_defs):
            emp = Employee(
                employee_code=code,
                full_name=name,
                email=email,
                phone=phone,
                department="Operations" if "NDR" in desig or "Ops" in desig else "Customer Experience",
                designation=desig,
                pod_id=pods[pod_code].id,
                is_active=True,
                joining_date=joining.replace(month=((idx % 9) + 1)),
                employment_type=EmploymentType.FULL_TIME,
                preferred_weekly_off=pref_off,
                secondary_weekly_off=(pref_off - 1) % 7 if not is_lead else None,
                max_assignments_per_day=max_day,
                max_working_days_per_week=max_week,
                availability_status=AvailabilityStatus.AVAILABLE,
            )
            db.add(emp)
            employees[code] = emp
        db.flush()

        # Assign Pod Leads and employee skills + weekly off rules
        for code, _name, _email, _phone, _desig, pod_code, pref_off, _max_day, max_week, skill_codes, is_lead in emp_defs:
            emp = employees[code]
            if is_lead:
                pods[pod_code].pod_lead_id = emp.id
            for sc in skill_codes:
                db.add(
                    EmployeeProcessSkill(
                        employee_id=emp.id,
                        process_id=processes[sc].id,
                        proficiency_level="EXPERT" if is_lead else "PROFICIENT",
                    )
                )
            db.add(
                WeeklyOffRule(
                    employee_id=emp.id,
                    preferred_day=pref_off,
                    secondary_day=(pref_off - 1) % 7 if not is_lead else None,
                    days_off_per_week=max(1, 7 - max_week),
                    pattern=WeeklyOffPattern.COVERAGE_FIRST,
                    effective_from=emp.joining_date,
                    notes="Coverage takes priority over preferred day off",
                )
            )
        db.flush()

        # ---------- 4. Brands (12 D2C brands: 10 single-resource + 2 multi-resource) ----------
        brand_defs = [
            ("BRD-ALPHA", "Brand Alpha (Kayaara Botanicals)", "Ayurvedic skincare brand. Single-resource showcase (CS 365d, ACC Mon-Sat, NDR Mon-Fri).", "Beauty & Personal Care"),
            ("BRD-BETA", "Brand Beta (VedaGlow Skincare)", "Multi-resource brand with separate process specialists and dedicated backup.", "Skincare & Wellness"),
            ("BRD-GAMMA", "Brand Gamma (UrbanChai Foods)", "Multi-resource brand with shared CS coverage (min 2 weekdays) and Retention lead.", "Food & Beverage"),
            ("BRD-04", "Nyra Athleisure", "Performance activewear D2C brand managed by a dedicated specialist.", "Apparel & Fashion"),
            ("BRD-05", "Tattva Ayurveda", "Herbal wellness supplements with dedicated daily operations support.", "Health & Wellness"),
            ("BRD-06", "Ziva Home & Living", "Minimalist homeware brand operating Monday through Friday.", "Home & Kitchen"),
            ("BRD-07", "SaffronSpoon Organics", "Farm-to-kitchen pantry essentials brand.", "Organic Grocery"),
            ("BRD-08", "VastraCraft Apparel", "Handloom ethnic wear D2C storefront.", "Apparel & Fashion"),
            ("BRD-09", "LumaNest Decor", "Modern lighting and interior decor brand.", "Home & Decor"),
            ("BRD-10", "Kinetix Nutrition", "Sports nutrition brand with 365-day Customer Support + backup.", "Sports Nutrition"),
            ("BRD-11", "Aaranya Jewels", "Demi-fine contemporary jewellery brand.", "Jewellery"),
            ("BRD-12", "EcoPaws Petcare", "Sustainable pet nutrition and accessories brand.", "Petcare"),
        ]
        brands: dict[str, Brand] = {}
        for code, name, desc, industry in brand_defs:
            brand = Brand(code=code, name=name, description=desc, industry=industry, is_active=True)
            db.add(brand)
            brands[code] = brand
        db.flush()

        # ---------- 5. Operating Rules & Assignments ----------
        eff_start = date(2026, 1, 1)

        def add_rule(
            brand_code: str,
            proc_code: str,
            cal_type: CalendarType,
            min_staff: int = 1,
            weekday_min: dict | None = None,
            shift: ShiftType = ShiftType.GENERAL,
            operate_holidays: bool | None = None,
            notes: str | None = None,
        ) -> None:
            db.add(
                OperatingRule(
                    brand_id=brands[brand_code].id,
                    process_id=processes[proc_code].id,
                    calendar_type=cal_type,
                    operating_weekdays=resolve_default_weekdays(cal_type),
                    operate_on_holidays=(cal_type == CalendarType.DAYS_365) if operate_holidays is None else operate_holidays,
                    min_staffing_default=min_staff,
                    weekday_min_staffing=weekday_min or {},
                    default_shift=shift,
                    notes=notes,
                    is_active=True,
                )
            )

        def assign(
            emp_code: str,
            brand_code: str,
            proc_code: str,
            resp: ResponsibilityType = ResponsibilityType.PRIMARY,
            shift: ShiftType = ShiftType.GENERAL,
        ) -> None:
            db.add(
                Assignment(
                    employee_id=employees[emp_code].id,
                    brand_id=brands[brand_code].id,
                    process_id=processes[proc_code].id,
                    shift=shift,
                    effective_start_date=eff_start,
                    status=AssignmentStatus.ACTIVE,
                    responsibility_type=resp,
                )
            )

        # Brand Alpha — SINGLE-RESOURCE SHOWCASE (CS: 365-day, ACC: Mon-Sat, NDR: Mon-Fri)
        # Note: Deliberately NO backup assigned to Brand Alpha CS so the scheduler honestly
        # flags the 7-day-vs-6-day pigeonhole conflict AND demonstrates Scenario 2/3/4/9!
        add_rule("BRD-ALPHA", "CS", CalendarType.DAYS_365, notes="365-day support incl. Sundays & holidays")
        add_rule("BRD-ALPHA", "ACC", CalendarType.MON_SAT_NO_HOLIDAYS, notes="Mon-Sat, holidays off")
        add_rule("BRD-ALPHA", "NDR", CalendarType.MON_FRI_NO_HOLIDAYS, notes="Mon-Fri business days only")
        assign("EMP-006", "BRD-ALPHA", "CS")
        assign("EMP-006", "BRD-ALPHA", "ACC")
        assign("EMP-006", "BRD-ALPHA", "NDR")

        # Brand Beta — MULTI-RESOURCE (separate processes + cross-trained backup)
        add_rule("BRD-BETA", "CS", CalendarType.DAYS_365, notes="365-day CS covered by Kabir + Neha backup")
        add_rule("BRD-BETA", "ACC", CalendarType.MON_SAT_NO_HOLIDAYS)
        add_rule("BRD-BETA", "NDR", CalendarType.MON_SAT_NO_HOLIDAYS)
        assign("EMP-016", "BRD-BETA", "CS")
        assign("EMP-017", "BRD-BETA", "ACC")
        assign("EMP-018", "BRD-BETA", "NDR")
        assign("EMP-019", "BRD-BETA", "CS", ResponsibilityType.BACKUP)
        assign("EMP-019", "BRD-BETA", "ACC", ResponsibilityType.BACKUP)
        assign("EMP-019", "BRD-BETA", "NDR", ResponsibilityType.BACKUP)

        # Brand Gamma — MULTI-RESOURCE (shared CS with day-specific min staffing + separate RET)
        add_rule(
            "BRD-GAMMA",
            "CS",
            CalendarType.DAILY_NO_HOLIDAYS,
            min_staff=2,
            weekday_min={"0": 2, "1": 2, "2": 2, "3": 2, "4": 2, "5": 1, "6": 1},
            notes="2 CS reps Mon-Fri, 1 CS rep Sat-Sun, closed on global holidays",
        )
        add_rule("BRD-GAMMA", "RET", CalendarType.MON_FRI_NO_HOLIDAYS)
        assign("EMP-020", "BRD-GAMMA", "CS")
        assign("EMP-021", "BRD-GAMMA", "CS")
        assign("EMP-022", "BRD-GAMMA", "CS")  # 3rd CS teammate ensures continuity when 1 takes leave!
        assign("EMP-023", "BRD-GAMMA", "RET")

        # Single-resource brands BRD-04 .. BRD-12
        # BRD-04 Nyra Athleisure (with cross-brand backup floater EMP-024)
        for p_code in ("CS", "ACC", "NDR"):
            add_rule("BRD-04", p_code, CalendarType.MON_SAT_NO_HOLIDAYS)
            assign("EMP-007", "BRD-04", p_code)
            assign("EMP-024", "BRD-04", p_code, ResponsibilityType.BACKUP)

        # BRD-05 Tattva Ayurveda (with backup floater EMP-025)
        for p_code in ("CS", "ACC", "RET"):
            add_rule("BRD-05", p_code, CalendarType.MON_SAT_NO_HOLIDAYS)
            assign("EMP-008", "BRD-05", p_code)
            assign("EMP-025", "BRD-05", p_code, ResponsibilityType.BACKUP)

        # BRD-06 Ziva Home & Living (Mon-Fri only)
        for p_code in ("CS", "NDR"):
            add_rule("BRD-06", p_code, CalendarType.MON_FRI_NO_HOLIDAYS)
            assign("EMP-009", "BRD-06", p_code)

        # BRD-07 SaffronSpoon Organics (backup EMP-024 cross-brand)
        for p_code in ("CS", "ACC", "NDR"):
            add_rule("BRD-07", p_code, CalendarType.MON_SAT_NO_HOLIDAYS)
            assign("EMP-010", "BRD-07", p_code)
            assign("EMP-029", "BRD-07", p_code, ResponsibilityType.BACKUP)

        # BRD-08 VastraCraft Apparel (backup EMP-030)
        for p_code in ("CS", "ACC"):
            add_rule("BRD-08", p_code, CalendarType.MON_SAT_NO_HOLIDAYS)
            assign("EMP-011", "BRD-08", p_code)
            assign("EMP-030", "BRD-08", p_code, ResponsibilityType.BACKUP)

        # BRD-09 LumaNest Decor (Mon-Fri only)
        for p_code in ("CS", "NDR", "RET"):
            add_rule("BRD-09", p_code, CalendarType.MON_FRI_NO_HOLIDAYS)
            assign("EMP-012", "BRD-09", p_code)

        # BRD-10 Kinetix Nutrition (365-day CS WITH backup EMP-026!)
        add_rule("BRD-10", "CS", CalendarType.DAYS_365, notes="365-day CS supported by Devika Nair backup")
        add_rule("BRD-10", "ACC", CalendarType.MON_SAT_NO_HOLIDAYS)
        add_rule("BRD-10", "NDR", CalendarType.MON_FRI_NO_HOLIDAYS)
        assign("EMP-013", "BRD-10", "CS")
        assign("EMP-013", "BRD-10", "ACC")
        assign("EMP-013", "BRD-10", "NDR")
        assign("EMP-026", "BRD-10", "CS", ResponsibilityType.BACKUP)
        assign("EMP-026", "BRD-10", "ACC", ResponsibilityType.BACKUP)

        # BRD-11 Aaranya Jewels (backup EMP-032)
        for p_code in ("CS", "ACC", "RET"):
            add_rule("BRD-11", p_code, CalendarType.MON_SAT_NO_HOLIDAYS)
            assign("EMP-014", "BRD-11", p_code)
            assign("EMP-032", "BRD-11", p_code, ResponsibilityType.BACKUP)

        # BRD-12 EcoPaws Petcare (backup EMP-031)
        for p_code in ("CS", "NDR"):
            add_rule("BRD-12", p_code, CalendarType.MON_SAT_NO_HOLIDAYS)
            assign("EMP-015", "BRD-12", p_code)
            assign("EMP-031", "BRD-12", p_code, ResponsibilityType.BACKUP)

        # Additional multi-brand backup link on EMP-024 (cross-brand impact demo)
        assign("EMP-024", "BRD-05", "CS", ResponsibilityType.BACKUP)
        assign("EMP-028", "BRD-06", "CS", ResponsibilityType.BACKUP)
        assign("EMP-027", "BRD-09", "NDR", ResponsibilityType.BACKUP)

        db.flush()

        # ---------- 6. Public Holidays (Global & Brand-Specific across 2026–2027) ----------
        holidays_data = [
            ("Republic Day", date(2026, 1, 26), HolidayType.NATIONAL, True, []),
            ("Holi", date(2026, 3, 4), HolidayType.NATIONAL, True, []),
            ("Independence Day", date(2026, 8, 15), HolidayType.NATIONAL, True, []),
            ("Gandhi Jayanti", date(2026, 10, 2), HolidayType.NATIONAL, True, []),
            ("Diwali", date(2026, 11, 8), HolidayType.NATIONAL, True, []),
            ("Christmas Day", date(2026, 12, 25), HolidayType.NATIONAL, True, []),
            (
                "Year-End Retail Offsite (Brand Holiday)",
                date(2026, 12, 31),
                HolidayType.BRAND_SPECIFIC,
                False,
                ["BRD-04", "BRD-08"],
            ),
            ("New Year's Day", date(2027, 1, 1), HolidayType.COMPANY, True, []),
            ("Republic Day 2027", date(2027, 1, 26), HolidayType.NATIONAL, True, []),
        ]
        for h_name, h_date, h_type, is_global, b_codes in holidays_data:
            holiday = Holiday(
                name=h_name,
                date=h_date,
                holiday_type=h_type,
                is_global=is_global,
                description=f"{h_type.value.replace('_', ' ').title()} holiday",
            )
            if not is_global:
                holiday.brands = [brands[bc] for bc in b_codes]
            db.add(holiday)

        # ---------- 7. Demo Auth Users ----------
        admin_user = User(
            email=settings.demo_admin_email.lower(),
            full_name="System Administrator",
            password_hash=hash_password(settings.demo_admin_password),
            role=UserRole.ADMIN,
            is_active=True,
        )
        ops_user = User(
            email=settings.demo_ops_email.lower(),
            full_name="Kavita Deshmukh (Ops Manager)",
            password_hash=hash_password(settings.demo_ops_password),
            role=UserRole.OPERATIONS_MANAGER,
            is_active=True,
        )
        pod_lead_user = User(
            email=settings.demo_pod_lead_email.lower(),
            full_name="Aarav Sharma",
            password_hash=hash_password(settings.demo_pod_lead_password),
            role=UserRole.POD_LEAD,
            employee_id=employees["EMP-001"].id,
            is_active=True,
        )
        db.add_all([admin_user, ops_user, pod_lead_user])
        db.flush()

        # ---------- 8. Leaves & Comp-Offs ----------
        leaves_data = [
            ("EMP-016", LeaveType.PLANNED, date(2026, 12, 10), date(2026, 12, 11), LeaveStatus.APPROVED, "Family function in Pune", True),
            ("EMP-020", LeaveType.CASUAL, date(2026, 12, 17), date(2026, 12, 18), LeaveStatus.APPROVED, "Personal errands", True),
            ("EMP-007", LeaveType.SICK, date(2026, 12, 14), date(2026, 12, 14), LeaveStatus.APPROVED, "Medical appointment", True),
            ("EMP-013", LeaveType.COMP_OFF, date(2026, 12, 22), date(2026, 12, 22), LeaveStatus.APPROVED, "Redeemed weekend holiday support", True),
            ("EMP-008", LeaveType.PLANNED, date(2026, 12, 28), date(2026, 12, 29), LeaveStatus.PENDING, "Year-end travel request", False),
            ("EMP-014", LeaveType.CASUAL, date(2026, 12, 30), date(2026, 12, 30), LeaveStatus.PENDING, "Personal leave request", False),
            ("EMP-011", LeaveType.EMERGENCY, date(2026, 12, 8), date(2026, 12, 8), LeaveStatus.REJECTED, "Overlapping sale peak", False),
            ("EMP-015", LeaveType.PLANNED, date(2027, 1, 5), date(2027, 1, 7), LeaveStatus.PENDING, "Upcoming January vacation", False),
        ]
        for emp_code, l_type, start_d, end_d, status, reason, approved in leaves_data:
            db.add(
                LeaveRequest(
                    employee_id=employees[emp_code].id,
                    leave_type=l_type,
                    start_date=start_d,
                    end_date=end_d,
                    reason=reason,
                    status=status,
                    approved_by_id=ops_user.id if approved or status == LeaveStatus.REJECTED else None,
                    rejection_reason="Peak festive volume — please coordinate backup" if status == LeaveStatus.REJECTED else None,
                )
            )

        db.add_all(
            [
                CompOff(
                    employee_id=employees["EMP-013"].id,
                    earned_date=date(2026, 11, 8),
                    used_date=date(2026, 12, 22),
                    expiry_date=date(2027, 2, 8),
                    reason="Worked Diwali 365-day CS queue",
                    status=CompOffStatus.USED,
                    approved_by_id=ops_user.id,
                ),
                CompOff(
                    employee_id=employees["EMP-016"].id,
                    earned_date=date(2026, 11, 8),
                    expiry_date=date(2027, 2, 8),
                    reason="Worked Diwali 365-day CS shift",
                    status=CompOffStatus.AVAILABLE,
                    approved_by_id=ops_user.id,
                ),
                CompOff(
                    employee_id=employees["EMP-026"].id,
                    earned_date=date(2026, 11, 15),
                    expiry_date=date(2027, 2, 15),
                    reason="Weekend surge backup coverage",
                    status=CompOffStatus.AVAILABLE,
                    approved_by_id=ops_user.id,
                ),
            ]
        )

        db.commit()

        # ---------- 9. Generate real initial roster for December 2026 ----------
        roster_info = None
        if generate_initial_roster and db.scalar(select(Roster.id).limit(1)) is None:
            today = date.today()
            roster = generate_monthly_roster(
                db=db,
                year=today.year,
                month=today.month,
                name=f"{today.strftime('%B %Y')} Master Roster (Initial)",
                notes=(
                    "Generated automatically on initial seed using the deterministic constraint-aware "
                    "scheduling engine. Brand Alpha intentionally lacks a Sunday backup to demonstrate "
                    "honest conflict detection and backup recommendations."
                ),
                generated_by_id=ops_user.id,
            )
            roster_info = {
                "roster_id": roster.id,
                "coverage_percentage": roster.coverage_percentage,
                "mandatory_conflicts": roster.mandatory_conflict_count,
                "warnings": roster.warning_count,
            }

        logger.info("Seed completed successfully!")
        return {
            "seeded": True,
            "pods": len(pods),
            "employees": len(employees),
            "brands": len(brands),
            "processes": len(processes),
            "initial_roster": roster_info,
        }
    finally:
        if owns_session:
            db.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    result = seed_database()
    print(result)
