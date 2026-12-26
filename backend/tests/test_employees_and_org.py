from sqlalchemy.orm import Session

from app.models.organization import Brand, Employee, Pod, Process
from app.services.roster_engine import generate_monthly_roster


def test_seed_meets_minimum_counts_and_80_20_distribution(seeded_db: Session):
    employees = seeded_db.query(Employee).all()
    brands = seeded_db.query(Brand).all()
    processes = seeded_db.query(Process).all()
    pods = seeded_db.query(Pod).all()

    assert len(employees) >= 30
    assert len(brands) >= 10
    assert len(processes) >= 4
    assert len(pods) == 5
    # Every active pod must have a valid non-duplicated pod lead
    lead_ids = set()
    for pod in pods:
        assert pod.pod_lead_id is not None
        assert pod.pod_lead_id not in lead_ids
        lead_ids.add(pod.pod_lead_id)


def test_employee_crud_and_soft_deactivation(client, auth_headers, seeded_db: Session):
    # Create employee
    pods = client.get("/api/pods", headers=auth_headers).json()
    create_resp = client.post(
        "/api/employees",
        headers=auth_headers,
        json={
            "employee_code": "EMP-900",
            "full_name": "Raghav Joshi",
            "email": "raghav.joshi@smartroster.app",
            "pod_id": pods[0]["id"],
            "joining_date": "2026-06-01",
            "employment_type": "FULL_TIME",
            "preferred_weekly_off": 6,
            "max_assignments_per_day": 3,
            "max_working_days_per_week": 6,
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    emp_id = create_resp.json()["id"]

    # Update employee
    upd = client.put(
        f"/api/employees/{emp_id}",
        headers=auth_headers,
        json={"designation": "Senior CX Associate", "preferred_weekly_off": 2},
    )
    assert upd.status_code == 200
    assert upd.json()["preferred_weekly_off"] == 2

    # Generate roster so EMP-900 has history
    generate_monthly_roster(seeded_db, 2026, 12)

    # Deleting employee with roster history must soft-deactivate instead of hard-deleting
    del_resp = client.delete(f"/api/employees/{emp_id}", headers=auth_headers)
    assert del_resp.status_code == 200
    assert del_resp.json()["action"] == "DEACTIVATED"

    check = client.get(f"/api/employees/{emp_id}", headers=auth_headers)
    assert check.status_code == 200
    assert check.json()["is_active"] is False


def test_duplicate_active_assignment_is_rejected(client, auth_headers):
    emps = client.get("/api/employees", headers=auth_headers).json()["items"]
    brands = client.get("/api/brands", headers=auth_headers).json()
    procs = client.get("/api/processes", headers=auth_headers).json()

    meera = next(e for e in emps if e["employee_code"] == "EMP-006")
    alpha = next(b for b in brands if b["code"] == "BRD-ALPHA")
    cs = next(p for p in procs if p["code"] == "CS")

    dup = client.post(
        "/api/assignments",
        headers=auth_headers,
        json={
            "employee_id": meera["id"],
            "brand_id": alpha["id"],
            "process_id": cs["id"],
            "shift": "GENERAL",
            "effective_start_date": "2026-06-01",
            "status": "ACTIVE",
            "responsibility_type": "PRIMARY",
        },
    )
    assert dup.status_code == 409


def test_dynamic_process_creation(client, auth_headers):
    resp = client.post(
        "/api/processes",
        headers=auth_headers,
        json={
            "code": "ESC",
            "name": "VIP Escalations",
            "description": "High priority order escalations",
            "default_calendar_type": "MON_FRI_NO_HOLIDAYS",
            "default_min_staffing": 1,
            "default_shift": "GENERAL",
            "required_skills": ["Escalation"],
        },
    )
    assert resp.status_code == 201
    assert resp.json()["code"] == "ESC"


def test_brand_staffing_models_include_single_and_multi(client, auth_headers):
    brands = client.get("/api/brands", headers=auth_headers).json()
    single = [b for b in brands if b["staffing_model"] == "SINGLE_RESOURCE"]
    multi = [b for b in brands if b["staffing_model"] == "MULTI_RESOURCE"]
    assert len(single) / len(brands) >= 0.70
    assert len(multi) >= 2
