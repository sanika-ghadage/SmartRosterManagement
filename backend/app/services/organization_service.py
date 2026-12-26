"""Service layer for Pods, Employees, Brands, Processes, and Assignments."""

from datetime import date
from typing import List, Optional

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import ConflictError, NotFoundError, ValidationDomainError
from app.models.calendar import OperatingRule, WeeklyOffPattern, WeeklyOffRule
from app.models.organization import (
    Assignment,
    AssignmentStatus,
    Brand,
    Employee,
    EmployeeProcessSkill,
    Pod,
    Process,
    ResponsibilityType,
)
from app.models.roster import RosterEntry
from app.schemas.organization import (
    AssignmentCreate,
    AssignmentResponse,
    AssignmentUpdate,
    BrandCreate,
    BrandResponse,
    BrandUpdate,
    EmployeeCreate,
    EmployeeResponse,
    EmployeeUpdate,
    PodCreate,
    PodResponse,
    PodUpdate,
    ProcessCreate,
    ProcessResponse,
    ProcessUpdate,
    SkillResponse,
)
from app.services.calendar_utils import resolve_default_weekdays


# ---------- Pods ----------
def serialize_pod(db: Session, pod: Pod) -> PodResponse:
    total_emp = db.scalar(select(func.count(Employee.id)).where(Employee.pod_id == pod.id)) or 0
    active_emp = (
        db.scalar(
            select(func.count(Employee.id)).where(Employee.pod_id == pod.id, Employee.is_active.is_(True))
        )
        or 0
    )
    lead_name = pod.pod_lead.full_name if pod.pod_lead else None
    return PodResponse(
        id=pod.id,
        code=pod.code,
        name=pod.name,
        description=pod.description,
        pod_lead_id=pod.pod_lead_id,
        is_active=pod.is_active,
        pod_lead_name=lead_name,
        employee_count=total_emp,
        active_employee_count=active_emp,
        created_at=pod.created_at,
        updated_at=pod.updated_at,
    )


def list_pods(db: Session, include_inactive: bool = True) -> List[PodResponse]:
    stmt = select(Pod).options(joinedload(Pod.pod_lead)).order_by(Pod.code)
    if not include_inactive:
        stmt = stmt.where(Pod.is_active.is_(True))
    pods = list(db.scalars(stmt).unique())
    return [serialize_pod(db, p) for p in pods]


def create_pod(db: Session, payload: PodCreate) -> PodResponse:
    if db.scalar(select(Pod).where(or_(Pod.code == payload.code.upper(), Pod.name == payload.name))):
        raise ConflictError("Pod with the same code or name already exists")
    if payload.pod_lead_id is not None:
        lead = db.get(Employee, payload.pod_lead_id)
        if lead is None or not lead.is_active:
            raise ValidationDomainError("Selected pod lead must be an existing active employee")

    pod = Pod(
        code=payload.code.upper().strip(),
        name=payload.name.strip(),
        description=payload.description,
        pod_lead_id=payload.pod_lead_id,
        is_active=payload.is_active,
    )
    db.add(pod)
    db.commit()
    pod = db.scalar(select(Pod).options(joinedload(Pod.pod_lead)).where(Pod.id == pod.id))
    return serialize_pod(db, pod)


def update_pod(db: Session, pod_id: int, payload: PodUpdate) -> PodResponse:
    pod = db.get(Pod, pod_id)
    if pod is None:
        raise NotFoundError("Pod not found")
    data = payload.model_dump(exclude_unset=True)
    if "is_active" in data and data["is_active"] is True:
        target_lead = data.get("pod_lead_id", pod.pod_lead_id)
        if target_lead is None:
            raise ValidationDomainError("An active pod must have a valid pod lead assigned")
    if "pod_lead_id" in data and data["pod_lead_id"] is not None:
        lead = db.get(Employee, data["pod_lead_id"])
        if lead is None or not lead.is_active:
            raise ValidationDomainError("Pod lead must be an existing active employee")
        # Ensure lead belongs to this pod without duplicating the employee record
        lead.pod_id = pod.id

    for k, v in data.items():
        setattr(pod, k, v)
    db.commit()
    pod = db.scalar(select(Pod).options(joinedload(Pod.pod_lead)).where(Pod.id == pod.id))
    return serialize_pod(db, pod)


def delete_pod(db: Session, pod_id: int) -> None:
    pod = db.get(Pod, pod_id)
    if pod is None:
        raise NotFoundError("Pod not found")
    emp_count = db.scalar(select(func.count(Employee.id)).where(Employee.pod_id == pod_id)) or 0
    if emp_count > 0:
        pod.is_active = False
        db.commit()
        return
    db.delete(pod)
    db.commit()


# ---------- Employees ----------
def serialize_employee(emp: Employee, lead_pod_ids: set[int]) -> EmployeeResponse:
    skills = [
        SkillResponse(
            process_id=sk.process_id,
            process_code=sk.process.code,
            process_name=sk.process.name,
            proficiency_level=sk.proficiency_level,
        )
        for sk in emp.process_skills
        if sk.process is not None
    ]
    active_assigns = [a for a in emp.assignments if a.status == AssignmentStatus.ACTIVE]
    brand_names = sorted({a.brand.name for a in active_assigns if a.brand is not None})
    process_codes = sorted({a.process.code for a in active_assigns if a.process is not None})
    return EmployeeResponse(
        id=emp.id,
        employee_code=emp.employee_code,
        full_name=emp.full_name,
        email=emp.email,
        phone=emp.phone,
        department=emp.department,
        designation=emp.designation,
        pod_id=emp.pod_id,
        is_active=emp.is_active,
        joining_date=emp.joining_date,
        employment_type=emp.employment_type,
        preferred_weekly_off=emp.preferred_weekly_off,
        secondary_weekly_off=emp.secondary_weekly_off,
        max_assignments_per_day=emp.max_assignments_per_day,
        max_working_days_per_week=emp.max_working_days_per_week,
        availability_status=emp.availability_status,
        pod_name=emp.pod.name if emp.pod else None,
        is_pod_lead=emp.id in lead_pod_ids,
        skills=skills,
        brand_names=brand_names,
        process_codes=process_codes,
        active_assignment_count=len(active_assigns),
        created_at=emp.created_at,
        updated_at=emp.updated_at,
    )


def _employee_query():
    return select(Employee).options(
        joinedload(Employee.pod),
        joinedload(Employee.process_skills).joinedload(EmployeeProcessSkill.process),
        joinedload(Employee.assignments).joinedload(Assignment.brand),
        joinedload(Employee.assignments).joinedload(Assignment.process),
    )


def _get_lead_employee_ids(db: Session) -> set[int]:
    return {lid for lid in db.scalars(select(Pod.pod_lead_id).where(Pod.pod_lead_id.is_not(None))) if lid is not None}


def list_employees(
    db: Session,
    search: Optional[str] = None,
    pod_id: Optional[int] = None,
    brand_id: Optional[int] = None,
    process_id: Optional[int] = None,
    is_active: Optional[bool] = None,
    sort_by: str = "employee_code",
    sort_dir: str = "asc",
    page: int = 1,
    page_size: int = 100,
) -> dict:
    stmt = _employee_query()
    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Employee.full_name.ilike(pattern),
                Employee.employee_code.ilike(pattern),
                Employee.email.ilike(pattern),
                Employee.designation.ilike(pattern),
            )
        )
    if pod_id is not None:
        stmt = stmt.where(Employee.pod_id == pod_id)
    if is_active is not None:
        stmt = stmt.where(Employee.is_active.is_(is_active))
    if brand_id is not None:
        emp_ids = select(Assignment.employee_id).where(
            Assignment.brand_id == brand_id, Assignment.status == AssignmentStatus.ACTIVE
        )
        stmt = stmt.where(Employee.id.in_(emp_ids))
    if process_id is not None:
        emp_ids = select(Assignment.employee_id).where(
            Assignment.process_id == process_id, Assignment.status == AssignmentStatus.ACTIVE
        )
        skill_emp_ids = select(EmployeeProcessSkill.employee_id).where(
            EmployeeProcessSkill.process_id == process_id
        )
        stmt = stmt.where(or_(Employee.id.in_(emp_ids), Employee.id.in_(skill_emp_ids)))

    sort_col_map = {
        "employee_code": Employee.employee_code,
        "full_name": Employee.full_name,
        "joining_date": Employee.joining_date,
        "department": Employee.department,
        "created_at": Employee.created_at,
    }
    sort_col = sort_col_map.get(sort_by, Employee.employee_code)
    stmt = stmt.order_by(sort_col.desc() if sort_dir.lower() == "desc" else sort_col.asc())

    all_rows = list(db.scalars(stmt).unique())
    total = len(all_rows)
    start = (page - 1) * page_size
    page_rows = all_rows[start : start + page_size]
    lead_ids = _get_lead_employee_ids(db)
    pages = max(1, (total + page_size - 1) // page_size)
    return {
        "items": [serialize_employee(e, lead_ids) for e in page_rows],
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": pages,
    }


def get_employee(db: Session, employee_id: int) -> EmployeeResponse:
    emp = db.scalar(_employee_query().where(Employee.id == employee_id))
    if emp is None:
        raise NotFoundError("Employee not found")
    return serialize_employee(emp, _get_lead_employee_ids(db))


def create_employee(db: Session, payload: EmployeeCreate) -> EmployeeResponse:
    code = payload.employee_code.upper().strip()
    email = payload.email.lower().strip()
    if db.scalar(select(Employee).where(or_(Employee.employee_code == code, Employee.email == email))):
        raise ConflictError("Employee with the same employee code or email already exists")
    if payload.pod_id is not None and db.get(Pod, payload.pod_id) is None:
        raise ValidationDomainError("Referenced pod does not exist")

    emp = Employee(
        employee_code=code,
        full_name=payload.full_name.strip(),
        email=email,
        phone=payload.phone,
        department=payload.department.strip(),
        designation=payload.designation.strip(),
        pod_id=payload.pod_id,
        is_active=payload.is_active,
        joining_date=payload.joining_date,
        employment_type=payload.employment_type,
        preferred_weekly_off=payload.preferred_weekly_off,
        secondary_weekly_off=payload.secondary_weekly_off,
        max_assignments_per_day=payload.max_assignments_per_day,
        max_working_days_per_week=payload.max_working_days_per_week,
        availability_status=payload.availability_status,
    )
    db.add(emp)
    db.flush()

    for pid in sorted(set(payload.skill_process_ids)):
        if db.get(Process, pid) is None:
            raise ValidationDomainError(f"Skill process {pid} does not exist")
        db.add(EmployeeProcessSkill(employee_id=emp.id, process_id=pid, proficiency_level="PROFICIENT"))

    db.add(
        WeeklyOffRule(
            employee_id=emp.id,
            preferred_day=emp.preferred_weekly_off,
            secondary_day=emp.secondary_weekly_off,
            days_off_per_week=max(1, 7 - emp.max_working_days_per_week),
            pattern=WeeklyOffPattern.COVERAGE_FIRST,
            effective_from=emp.joining_date,
        )
    )
    db.commit()
    return get_employee(db, emp.id)


def update_employee(db: Session, employee_id: int, payload: EmployeeUpdate) -> EmployeeResponse:
    emp = db.get(Employee, employee_id)
    if emp is None:
        raise NotFoundError("Employee not found")
    data = payload.model_dump(exclude_unset=True)
    skill_ids = data.pop("skill_process_ids", None)

    if "email" in data and data["email"] is not None:
        new_email = data["email"].lower().strip()
        existing = db.scalar(select(Employee).where(Employee.email == new_email, Employee.id != employee_id))
        if existing:
            raise ConflictError("Another employee already uses this email")
        data["email"] = new_email

    if "pod_id" in data and data["pod_id"] is not None and db.get(Pod, data["pod_id"]) is None:
        raise ValidationDomainError("Referenced pod does not exist")

    for k, v in data.items():
        setattr(emp, k, v)

    # Keep WeeklyOffRule synchronized when employee preferences change
    if "preferred_weekly_off" in data or "secondary_weekly_off" in data or "max_working_days_per_week" in data:
        rule = db.scalar(select(WeeklyOffRule).where(WeeklyOffRule.employee_id == emp.id))
        if rule:
            rule.preferred_day = emp.preferred_weekly_off
            rule.secondary_day = emp.secondary_weekly_off
            rule.days_off_per_week = max(1, 7 - emp.max_working_days_per_week)
        else:
            db.add(
                WeeklyOffRule(
                    employee_id=emp.id,
                    preferred_day=emp.preferred_weekly_off,
                    secondary_day=emp.secondary_weekly_off,
                    days_off_per_week=max(1, 7 - emp.max_working_days_per_week),
                    pattern=WeeklyOffPattern.COVERAGE_FIRST,
                    effective_from=emp.joining_date,
                )
            )

    if skill_ids is not None:
        for old_sk in db.scalars(select(EmployeeProcessSkill).where(EmployeeProcessSkill.employee_id == emp.id)):
            db.delete(old_sk)
        db.flush()
        for pid in sorted(set(skill_ids)):
            if db.get(Process, pid) is None:
                raise ValidationDomainError(f"Skill process {pid} does not exist")
            db.add(EmployeeProcessSkill(employee_id=emp.id, process_id=pid, proficiency_level="PROFICIENT"))

    db.commit()
    return get_employee(db, emp.id)


def deactivate_or_delete_employee(db: Session, employee_id: int) -> dict:
    """Prevent accidental deletion of employees with roster history; soft-deactivate instead."""
    emp = db.get(Employee, employee_id)
    if emp is None:
        raise NotFoundError("Employee not found")
    history_count = db.scalar(select(func.count(RosterEntry.id)).where(RosterEntry.employee_id == employee_id)) or 0
    if history_count > 0:
        emp.is_active = False
        db.commit()
        return {"action": "DEACTIVATED", "message": "Employee has roster history and was deactivated instead of deleted."}
    # Clear pod_lead references if any
    for pod in db.scalars(select(Pod).where(Pod.pod_lead_id == employee_id)):
        pod.pod_lead_id = None
    db.delete(emp)
    db.commit()
    return {"action": "DELETED", "message": "Employee deleted permanently."}


# ---------- Brands ----------
def serialize_brand(brand: Brand) -> BrandResponse:
    active_assigns = [a for a in brand.assignments if a.status == AssignmentStatus.ACTIVE]
    all_emp_ids = {a.employee_id for a in active_assigns}
    primary_emp_ids = {a.employee_id for a in active_assigns if a.responsibility_type == ResponsibilityType.PRIMARY}
    proc_codes = sorted({a.process.code for a in active_assigns if a.process} | {r.process.code for r in brand.operating_rules if r.is_active and r.process})
    emp_names = sorted({a.employee.full_name for a in active_assigns if a.employee})
    if len(primary_emp_ids) == 0:
        model = "UNASSIGNED"
    elif len(primary_emp_ids) == 1:
        model = "SINGLE_RESOURCE"
    else:
        model = "MULTI_RESOURCE"
    return BrandResponse(
        id=brand.id,
        code=brand.code,
        name=brand.name,
        description=brand.description,
        industry=brand.industry,
        is_active=brand.is_active,
        assigned_employee_count=len(all_emp_ids),
        primary_employee_count=len(primary_emp_ids),
        assigned_process_count=len(proc_codes),
        staffing_model=model,
        process_codes=proc_codes,
        employee_names=emp_names,
        created_at=brand.created_at,
        updated_at=brand.updated_at,
    )


def list_brands(db: Session, include_inactive: bool = True) -> List[BrandResponse]:
    stmt = (
        select(Brand)
        .options(
            joinedload(Brand.assignments).joinedload(Assignment.employee),
            joinedload(Brand.assignments).joinedload(Assignment.process),
            joinedload(Brand.operating_rules).joinedload(OperatingRule.process),
        )
        .order_by(Brand.code)
    )
    if not include_inactive:
        stmt = stmt.where(Brand.is_active.is_(True))
    return [serialize_brand(b) for b in db.scalars(stmt).unique()]


def create_brand(db: Session, payload: BrandCreate) -> BrandResponse:
    code = payload.code.upper().strip()
    if db.scalar(select(Brand).where(or_(Brand.code == code, Brand.name == payload.name.strip()))):
        raise ConflictError("Brand with the same code or name already exists")
    brand = Brand(
        code=code,
        name=payload.name.strip(),
        description=payload.description,
        industry=payload.industry.strip(),
        is_active=payload.is_active,
    )
    db.add(brand)
    db.commit()
    brand = db.scalar(
        select(Brand)
        .options(
            joinedload(Brand.assignments).joinedload(Assignment.employee),
            joinedload(Brand.assignments).joinedload(Assignment.process),
            joinedload(Brand.operating_rules).joinedload(OperatingRule.process),
        )
        .where(Brand.id == brand.id)
    )
    return serialize_brand(brand)


def update_brand(db: Session, brand_id: int, payload: BrandUpdate) -> BrandResponse:
    brand = db.get(Brand, brand_id)
    if brand is None:
        raise NotFoundError("Brand not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(brand, k, v)
    db.commit()
    brand = db.scalar(
        select(Brand)
        .options(
            joinedload(Brand.assignments).joinedload(Assignment.employee),
            joinedload(Brand.assignments).joinedload(Assignment.process),
            joinedload(Brand.operating_rules).joinedload(OperatingRule.process),
        )
        .where(Brand.id == brand.id)
    )
    return serialize_brand(brand)


def delete_brand(db: Session, brand_id: int) -> None:
    brand = db.get(Brand, brand_id)
    if brand is None:
        raise NotFoundError("Brand not found")
    has_assigns = db.scalar(select(func.count(Assignment.id)).where(Assignment.brand_id == brand_id)) or 0
    if has_assigns > 0:
        brand.is_active = False
        db.commit()
        return
    db.delete(brand)
    db.commit()


# ---------- Processes ----------
def serialize_process(proc: Process) -> ProcessResponse:
    active_assigns = [a for a in proc.assignments if a.status == AssignmentStatus.ACTIVE]
    emp_ids = {a.employee_id for a in active_assigns}
    brand_ids = {a.brand_id for a in active_assigns} | {r.brand_id for r in proc.operating_rules if r.is_active}
    return ProcessResponse(
        id=proc.id,
        code=proc.code,
        name=proc.name,
        description=proc.description,
        default_calendar_type=proc.default_calendar_type,
        default_min_staffing=proc.default_min_staffing,
        default_shift=proc.default_shift,
        required_skills=list(proc.required_skills or []),
        is_active=proc.is_active,
        assigned_employee_count=len(emp_ids),
        brand_count=len(brand_ids),
        created_at=proc.created_at,
        updated_at=proc.updated_at,
    )


def list_processes(db: Session, include_inactive: bool = True) -> List[ProcessResponse]:
    stmt = (
        select(Process)
        .options(joinedload(Process.assignments), joinedload(Process.operating_rules))
        .order_by(Process.code)
    )
    if not include_inactive:
        stmt = stmt.where(Process.is_active.is_(True))
    return [serialize_process(p) for p in db.scalars(stmt).unique()]


def create_process(db: Session, payload: ProcessCreate) -> ProcessResponse:
    code = payload.code.upper().strip()
    if db.scalar(select(Process).where(or_(Process.code == code, Process.name == payload.name.strip()))):
        raise ConflictError("Process with the same code or name already exists")
    proc = Process(
        code=code,
        name=payload.name.strip(),
        description=payload.description,
        default_calendar_type=payload.default_calendar_type,
        default_min_staffing=payload.default_min_staffing,
        default_shift=payload.default_shift,
        required_skills=payload.required_skills,
        is_active=payload.is_active,
    )
    db.add(proc)
    db.commit()
    proc = db.scalar(
        select(Process).options(joinedload(Process.assignments), joinedload(Process.operating_rules)).where(Process.id == proc.id)
    )
    return serialize_process(proc)


def update_process(db: Session, process_id: int, payload: ProcessUpdate) -> ProcessResponse:
    proc = db.get(Process, process_id)
    if proc is None:
        raise NotFoundError("Process not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(proc, k, v)
    db.commit()
    proc = db.scalar(
        select(Process).options(joinedload(Process.assignments), joinedload(Process.operating_rules)).where(Process.id == proc.id)
    )
    return serialize_process(proc)


def delete_process(db: Session, process_id: int) -> None:
    proc = db.get(Process, process_id)
    if proc is None:
        raise NotFoundError("Process not found")
    has_assigns = db.scalar(select(func.count(Assignment.id)).where(Assignment.process_id == process_id)) or 0
    if has_assigns > 0:
        proc.is_active = False
        db.commit()
        return
    db.delete(proc)
    db.commit()


# ---------- Assignments ----------
def serialize_assignment(a: Assignment) -> AssignmentResponse:
    return AssignmentResponse(
        id=a.id,
        employee_id=a.employee_id,
        brand_id=a.brand_id,
        process_id=a.process_id,
        shift=a.shift,
        effective_start_date=a.effective_start_date,
        effective_end_date=a.effective_end_date,
        status=a.status,
        responsibility_type=a.responsibility_type,
        employee_code=a.employee.employee_code if a.employee else "",
        employee_name=a.employee.full_name if a.employee else "",
        pod_name=a.employee.pod.name if (a.employee and a.employee.pod) else None,
        brand_code=a.brand.code if a.brand else "",
        brand_name=a.brand.name if a.brand else "",
        process_code=a.process.code if a.process else "",
        process_name=a.process.name if a.process else "",
        created_at=a.created_at,
        updated_at=a.updated_at,
    )


def _dates_overlap(start1: date, end1: Optional[date], start2: date, end2: Optional[date]) -> bool:
    e1 = end1 or date(9999, 12, 31)
    e2 = end2 or date(9999, 12, 31)
    return start1 <= e2 and start2 <= e1


def list_assignments(
    db: Session,
    employee_id: Optional[int] = None,
    brand_id: Optional[int] = None,
    process_id: Optional[int] = None,
    status: Optional[AssignmentStatus] = None,
) -> List[AssignmentResponse]:
    stmt = (
        select(Assignment)
        .options(
            joinedload(Assignment.employee).joinedload(Employee.pod),
            joinedload(Assignment.brand),
            joinedload(Assignment.process),
        )
        .order_by(Assignment.brand_id, Assignment.process_id, Assignment.responsibility_type, Assignment.employee_id)
    )
    if employee_id is not None:
        stmt = stmt.where(Assignment.employee_id == employee_id)
    if brand_id is not None:
        stmt = stmt.where(Assignment.brand_id == brand_id)
    if process_id is not None:
        stmt = stmt.where(Assignment.process_id == process_id)
    if status is not None:
        stmt = stmt.where(Assignment.status == status)
    return [serialize_assignment(a) for a in db.scalars(stmt).unique()]


def create_assignment(db: Session, payload: AssignmentCreate) -> AssignmentResponse:
    if payload.effective_end_date and payload.effective_end_date < payload.effective_start_date:
        raise ValidationDomainError("effective_end_date cannot be before effective_start_date")

    emp = db.get(Employee, payload.employee_id)
    brand = db.get(Brand, payload.brand_id)
    proc = db.get(Process, payload.process_id)
    if emp is None or not emp.is_active:
        raise ValidationDomainError("Employee must exist and be active")
    if brand is None or not brand.is_active:
        raise ValidationDomainError("Brand must exist and be active")
    if proc is None or not proc.is_active:
        raise ValidationDomainError("Process must exist and be active")

    # Prevent duplicate overlapping active assignments for same (employee, brand, process, shift)
    existing = list(
        db.scalars(
            select(Assignment).where(
                Assignment.employee_id == payload.employee_id,
                Assignment.brand_id == payload.brand_id,
                Assignment.process_id == payload.process_id,
                Assignment.status == AssignmentStatus.ACTIVE,
            )
        )
    )
    for ex in existing:
        if payload.status == AssignmentStatus.ACTIVE and _dates_overlap(
            ex.effective_start_date, ex.effective_end_date, payload.effective_start_date, payload.effective_end_date
        ):
            raise ConflictError(
                f"{emp.full_name} already has an active overlapping assignment for {brand.name} / {proc.name}"
            )

    assignment = Assignment(
        employee_id=payload.employee_id,
        brand_id=payload.brand_id,
        process_id=payload.process_id,
        shift=payload.shift,
        effective_start_date=payload.effective_start_date,
        effective_end_date=payload.effective_end_date,
        status=payload.status,
        responsibility_type=payload.responsibility_type,
    )
    db.add(assignment)

    # Ensure matching skill record exists for employee
    has_skill = db.scalar(
        select(EmployeeProcessSkill).where(
            EmployeeProcessSkill.employee_id == emp.id,
            EmployeeProcessSkill.process_id == proc.id,
        )
    )
    if not has_skill:
        db.add(EmployeeProcessSkill(employee_id=emp.id, process_id=proc.id, proficiency_level="PROFICIENT"))

    # Ensure an operating rule exists for this (brand, process) so the scheduler sees it immediately
    existing_rule = db.scalar(
        select(OperatingRule).where(
            OperatingRule.brand_id == brand.id,
            OperatingRule.process_id == proc.id,
        )
    )
    if not existing_rule:
        db.add(
            OperatingRule(
                brand_id=brand.id,
                process_id=proc.id,
                calendar_type=proc.default_calendar_type,
                operating_weekdays=resolve_default_weekdays(proc.default_calendar_type),
                operate_on_holidays=(proc.default_calendar_type.value == "DAYS_365"),
                min_staffing_default=proc.default_min_staffing,
                weekday_min_staffing={},
                default_shift=proc.default_shift,
                is_active=True,
            )
        )

    db.commit()
    assignment = db.scalar(
        select(Assignment)
        .options(
            joinedload(Assignment.employee).joinedload(Employee.pod),
            joinedload(Assignment.brand),
            joinedload(Assignment.process),
        )
        .where(Assignment.id == assignment.id)
    )
    return serialize_assignment(assignment)


def update_assignment(db: Session, assignment_id: int, payload: AssignmentUpdate) -> AssignmentResponse:
    assignment = db.get(Assignment, assignment_id)
    if assignment is None:
        raise NotFoundError("Assignment not found")
    data = payload.model_dump(exclude_unset=True)
    start = data.get("effective_start_date", assignment.effective_start_date)
    end = data.get("effective_end_date", assignment.effective_end_date)
    if end is not None and end < start:
        raise ValidationDomainError("effective_end_date cannot be before effective_start_date")

    for k, v in data.items():
        setattr(assignment, k, v)
    db.commit()
    assignment = db.scalar(
        select(Assignment)
        .options(
            joinedload(Assignment.employee).joinedload(Employee.pod),
            joinedload(Assignment.brand),
            joinedload(Assignment.process),
        )
        .where(Assignment.id == assignment.id)
    )
    return serialize_assignment(assignment)


def delete_assignment(db: Session, assignment_id: int) -> None:
    assignment = db.get(Assignment, assignment_id)
    if assignment is None:
        raise NotFoundError("Assignment not found")
    db.delete(assignment)
    db.commit()
