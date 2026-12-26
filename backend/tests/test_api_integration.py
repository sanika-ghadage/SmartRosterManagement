from fastapi.testclient import TestClient


def test_health_endpoint(client: TestClient):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "healthy"


def test_protected_routes_require_jwt(client: TestClient):
    assert client.get("/api/employees").status_code == 401
    assert client.get("/api/rosters").status_code == 401


def test_pod_lead_cannot_generate_roster(client: TestClient):
    login = client.post(
        "/api/auth/login",
        json={"email": "lead.aura@smartroster.app", "password": "PodLead@123"},
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    gen = client.post("/api/rosters/generate", headers=headers, json={"month": 12, "year": 2026})
    assert gen.status_code == 403


def test_pod_lead_strictly_scoped_to_own_pod(client: TestClient, auth_headers: dict):
    gen = client.post("/api/rosters/generate", headers=auth_headers, json={"month": 12, "year": 2026})
    assert gen.status_code == 201
    roster_id = gen.json()["id"]

    pods = client.get("/api/pods", headers=auth_headers).json()
    aura_pod = next(p for p in pods if p["code"] == "POD-01")
    other_pod = next(p for p in pods if p["code"] == "POD-02")

    lead_login = client.post(
        "/api/auth/login",
        json={"email": "lead.aura@smartroster.app", "password": "PodLead@123"},
    )
    lead_headers = {"Authorization": f"Bearer {lead_login.json()['access_token']}"}

    # Explicit request for another pod must be forbidden
    forbidden = client.get(f"/api/rosters/{roster_id}?pod_id={other_pod['id']}", headers=lead_headers)
    assert forbidden.status_code == 403

    # Omitting pod_id must return ONLY entries from the Pod Lead's assigned pod
    own = client.get(f"/api/rosters/{roster_id}", headers=lead_headers)
    assert own.status_code == 200
    assert len(own.json()["entries"]) > 0
    assert all(e["pod_id"] == aura_pod["id"] for e in own.json()["entries"])


def test_operating_rule_update_validation_and_assignment_edit(client: TestClient, auth_headers: dict):
    rules = client.get("/api/operating-rules", headers=auth_headers).json()
    rule_id = rules[0]["id"]

    bad_key = client.put(
        f"/api/operating-rules/{rule_id}",
        headers=auth_headers,
        json={"weekday_min_staffing": {"9": 2}},
    )
    assert bad_key.status_code == 422

    bad_val = client.put(
        f"/api/operating-rules/{rule_id}",
        headers=auth_headers,
        json={"weekday_min_staffing": {"0": 0}},
    )
    assert bad_val.status_code == 422

    good = client.put(
        f"/api/operating-rules/{rule_id}",
        headers=auth_headers,
        json={"weekday_min_staffing": {"0": 2, "6": 1}},
    )
    assert good.status_code == 200
    assert good.json()["weekday_min_staffing"] == {"0": 2, "6": 1}

    # Edit an existing assignment
    assignments = client.get("/api/assignments", headers=auth_headers).json()
    aid = assignments[0]["id"]
    upd = client.put(
        f"/api/assignments/{aid}",
        headers=auth_headers,
        json={"shift": "FLEX", "responsibility_type": "BACKUP"},
    )
    assert upd.status_code == 200
    assert upd.json()["shift"] == "FLEX"
    assert upd.json()["responsibility_type"] == "BACKUP"


def test_end_to_end_roster_generation_dashboard_and_exports(client: TestClient, auth_headers: dict):
    # Generate roster
    gen = client.post(
        "/api/rosters/generate",
        headers=auth_headers,
        json={"month": 12, "year": 2026, "name": "Dec 2026 E2E Roster"},
    )
    assert gen.status_code == 201, gen.text
    roster_id = gen.json()["id"]

    # Dashboard metrics reflect real DB records
    summary = client.get("/api/dashboard/summary", headers=auth_headers)
    assert summary.status_code == 200
    s_data = summary.json()
    assert s_data["total_employees"] >= 30
    assert s_data["total_brands"] >= 10
    assert s_data["active_roster_id"] == roster_id

    analytics = client.get("/api/dashboard/analytics", headers=auth_headers)
    assert analytics.status_code == 200
    assert len(analytics.json()["employees_by_pod"]) == 5

    # Coverage summary
    cov = client.get(f"/api/coverage/summary?roster_id={roster_id}", headers=auth_headers)
    assert cov.status_code == 200
    assert cov.json()["total_required_slots"] > 0

    # Dry-run manual edit preview
    detail = client.get(f"/api/rosters/{roster_id}", headers=auth_headers).json()
    working_entry = next(e for e in detail["entries"] if e["entry_status"] == "WORKING")
    preview = client.put(
        f"/api/rosters/{roster_id}/entries/{working_entry['id']}",
        headers=auth_headers,
        json={"entry_status": "WEEKLY_OFF", "dry_run": True},
    )
    assert preview.status_code == 200
    assert preview.json()["dry_run"] is True

    # CSV and Excel exports
    csv_resp = client.get(f"/api/reports/attendance/export?format=csv&roster_id={roster_id}", headers=auth_headers)
    assert csv_resp.status_code == 200
    assert "Employee Code" in csv_resp.text

    xlsx_resp = client.get(f"/api/reports/brand_coverage/export?format=xlsx&roster_id={roster_id}", headers=auth_headers)
    assert xlsx_resp.status_code == 200
    assert len(xlsx_resp.content) > 500
