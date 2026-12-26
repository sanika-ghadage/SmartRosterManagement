# Smart Roster Management System

A production-ready, full-stack workforce roster management system built for D2C customer experience and operations teams managing multiple brands, operational processes, and pods.

Built for the **DataStraw Tech Internship Hiring Assignment**.

---

## 1. Project Overview

The **Smart Roster Management System** solves the operational scheduling problem of managing 30+ employees across heterogeneous D2C brands—where ~80% of brands rely on a single dedicated resource covering multiple processes, while multi-resource brands split or share processes with distinct operating calendars, holidays, weekly-off rules, and minimum staffing requirements.

Rather than acting as a static spreadsheet or mock calendar, the application uses a **FastAPI + SQLAlchemy 2.x + PostgreSQL** backend with a **deterministic constraint-aware scheduling engine**, a **dedicated conflict detection and coverage validation service**, **live manual-edit impact previews**, **affected-date partial regeneration with backup recommendations**, and a modern **React 18 + TypeScript + Tailwind CSS** operations dashboard.

---

## 2. Problem Statement

Growing CX/operations teams managing D2C brands face compounding scheduling complexity:
- **Asymmetric staffing models**: Most brands have a single dedicated specialist covering CS, ACC, and NDR, while larger brands have 2–3 specialists splitting or sharing queues.
- **Per-process calendars**: Within a single brand, Customer Support may run 365 days/year (including Sundays and public holidays), Abandoned Cart Conversions may run Mon–Sat excluding holidays, and NDR may run Mon–Fri excluding holidays.
- **Single-point-of-failure risk**: Assigning a weekly off or approving leave for a dedicated specialist can leave an entire brand uncovered.
- **Mid-month disruptions**: Unplanned leave or availability changes require targeted revalidation and backup lookup without rebuilding an entire monthly roster manually.
- **Mandatory constraints vs. soft preferences**: Client SLA coverage overrides a preferred weekly-off day, while approved leave and incompatible overlapping shifts must never be silently violated.

---

## 3. Features

- **12-module Operations Dashboard**: Live DB-computed summary cards (10 KPIs), 6 Recharts analytics visualizations, and clickable operational alerts.
- **Employee Management**: Full CRUD, process skills, preferred/secondary weekly offs, daily/weekly workload limits, search, multi-facet filtering (pod, brand, process, status), sorting, and safe soft-deactivation when roster history exists.
- **Pods & Teams**: Manage operational pods with validated non-duplicated pod leads and pod-level coverage views.
- **Brand & Process Management**: Dynamic CRUD for D2C brands and configurable operational processes (no code changes required to add new processes).
- **Resource Allocations (Assignments)**: Many-to-many employee–brand–process assignments supporting `PRIMARY` and `BACKUP` roles, shift assignments, effective date ranges, and overlap prevention.
- **Working Calendars & Business Rules**: Independent brand-process operating rules (`365-Day`, `Daily excl. holidays`, `Mon–Sat excl. holidays`, `Mon–Fri excl. holidays`, `Custom weekdays`), day-specific minimum staffing overrides, and holiday participation flags.
- **Leave, Comp-Off & Availability Management**: Full leave approval workflow where **only approved leave blocks scheduling** and pending leaves surface as non-mandatory planning-risk warnings.
- **Public & Brand-Specific Holidays**: Global and brand-scoped holidays respecting per-process `operate_on_holidays` rules.
- **Deterministic Monthly Roster Generation**: Reproducible constraint-aware greedy scheduler with employee-day coherent weekly offs, multi-process consolidation, fairness scoring, and explicit conflict emission.
- **Coverage Validation & Conflict Detection**: Distinguishes mandatory violations (blocking publication) from soft preference warnings, with exact coverage percentage formulas excluding non-operating days.
- **Manual Editing with Live Impact Preview**: Dry-run validation preview showing coverage before/after, newly created conflicts, resolved conflicts, and full audit logging in `roster_change_logs`.
- **Affected-Date Revalidation & Backup Recommendations**: Handle mid-month unavailability for both single-resource and multi-resource brands without regenerating the whole month.
- **5 Stakeholder Roster Views**: Company-wide, Pod-wise, Brand-wise, Process-wise, and Employee-wise calendar views with color-coded status labels.
- **8 Operational Reports & Exports**: Attendance summary, brand coverage, process staffing, pod workload, weekly-off distribution, leave summary, conflict report, and full monthly roster export in **CSV** and **Excel (`.xlsx`)**.
- **Role-Based Authentication**: JWT auth + bcrypt password hashing across `ADMIN`, `OPERATIONS_MANAGER`, and `POD_LEAD` roles.

---

## 4. Technology Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, React Router, TanStack Query, Axios, Recharts, Lucide React, React Hook Form, Zod |
| **Backend** | Python 3.12+, FastAPI, SQLAlchemy 2.x, Pydantic v2, Alembic, psycopg3, PyJWT, bcrypt, openpyxl, Uvicorn |
| **Database** | PostgreSQL 16 (production & Docker Compose; never SQLite in production) |
| **Testing & Linting** | Pytest, Vitest, React Testing Library, Ruff, ESLint, TypeScript `tsc` |
| **DevOps** | Docker (multi-stage builds), Docker Compose, Nginx reverse proxy, GitHub Actions CI/CD, Render Blueprint (`render.yaml`) |

---

## 5. Architecture Diagram

```mermaid
flowchart LR
    Browser["Browser (React 18 + Vite SPA)"]
    Nginx["Nginx Container\n(Static SPA + /api Reverse Proxy)"]
    API["FastAPI Backend\n(Uvicorn, JWT Auth, Pydantic v2)"]
    Engine["Scheduling Engine\n(roster_engine.py)"]
    Validator["Validation Engine\n(validation_engine.py)"]
    Reports["Reporting Service\n(CSV / openpyxl XLSX)"]
    PG[("PostgreSQL 16\n(18 Normalized Tables)")]

    Browser -->|HTTP / HTTPS| Nginx
    Nginx -->|"/api/* & /health"| API
    API --> Engine
    API --> Validator
    API --> Reports
    Engine --> Validator
    API -->|SQLAlchemy 2.x| PG
    Engine --> PG
    Validator --> PG
    Reports --> PG
```

---

## 6. Database Schema Diagram

```mermaid
erDiagram
    PODS ||--o{ EMPLOYEES : contains
    EMPLOYEES ||--o| PODS : leads
    EMPLOYEES ||--o| USERS : linked_account
    EMPLOYEES ||--o| WEEKLY_OFF_RULES : has
    EMPLOYEES ||--o{ EMPLOYEE_PROCESS_SKILLS : possesses
    PROCESSES ||--o{ EMPLOYEE_PROCESS_SKILLS : requires
    EMPLOYEES ||--o{ ASSIGNMENTS : assigned
    BRANDS ||--o{ ASSIGNMENTS : staffed_by
    PROCESSES ||--o{ ASSIGNMENTS : performed_for
    BRANDS ||--o{ OPERATING_RULES : governed_by
    PROCESSES ||--o{ OPERATING_RULES : configures
    HOLIDAYS ||--o{ HOLIDAY_BRANDS : scopes
    BRANDS ||--o{ HOLIDAY_BRANDS : observes
    EMPLOYEES ||--o{ EMPLOYEE_AVAILABILITY : overrides
    EMPLOYEES ||--o{ LEAVE_REQUESTS : submits
    EMPLOYEES ||--o{ COMP_OFFS : earns
    ROSTERS ||--o{ ROSTER_ENTRIES : contains
    ROSTERS ||--o{ SCHEDULING_CONFLICTS : flags
    ROSTERS ||--o{ ROSTER_CHANGE_LOGS : audits
```

**Tables (18 normalized relational tables)**: `users`, `pods`, `employees`, `brands`, `processes`, `employee_process_skills`, `assignments`, `operating_rules`, `weekly_off_rules`, `employee_availability`, `holidays`, `holiday_brands`, `leave_requests`, `comp_offs`, `rosters`, `roster_entries`, `scheduling_conflicts`, `roster_change_logs`.

---

## 7. Project Directory Structure

```text
Smart Roster Management System/
├── backend/
│   ├── alembic/                  # Database migrations (0001_initial_schema.py)
│   ├── alembic.ini
│   ├── app/
│   │   ├── api/                  # Thin FastAPI REST routers
│   │   ├── core/                 # bcrypt/JWT security, RBAC deps, domain exceptions
│   │   ├── models/               # SQLAlchemy 2.x ORM models
│   │   ├── schemas/              # Pydantic request/response schemas
│   │   ├── services/             # roster_engine, validation_engine, reports, CRUD services
│   │   ├── config.py             # Environment settings (PostgreSQL default)
│   │   ├── database.py           # SQLAlchemy engine & session factory
│   │   ├── main.py               # FastAPI app, CORS, error handlers, /health
│   │   └── seed.py               # Idempotent realistic Indian D2C dataset
│   ├── tests/                    # Pytest unit & API integration tests
│   ├── Dockerfile                # Python 3.12-slim non-root production image
│   ├── entrypoint.sh             # Runs migrations, optional seed, and Uvicorn
│   └── requirements.txt          # Pinned backend dependencies
├── frontend/
│   ├── src/
│   │   ├── api/                  # Axios client & typed API endpoints
│   │   ├── components/           # Layout, ProtectedRoute, reusable UI & roster modals
│   │   ├── contexts/             # AuthContext & ToastContext
│   │   ├── pages/                # 14 complete application pages
│   │   ├── test/                 # Vitest + React Testing Library tests
│   │   ├── types/                # TypeScript domain interfaces
│   │   └── utils/                # Date, calendar, and formatting helpers
│   ├── Dockerfile                # Multi-stage Node 22 build -> Nginx 1.27 Alpine
│   ├── nginx.conf.template       # SPA routing + /api proxy (envsubst configurable)
│   └── package.json
├── .github/workflows/ci.yml      # CI/CD: typecheck, lint, test, PG16, Docker builds
├── docker-compose.yml            # Local full-stack orchestration (db + backend + frontend)
├── render.yaml                   # Render Blueprint (PostgreSQL + backend + frontend)
├── .env.example                  # Documented environment variable template
└── README.md
```

---

## 8. Local Installation (Without Docker)

### Prerequisites
- Python 3.12+
- Node.js 20+ (LTS)
- PostgreSQL 15+ running locally

### Backend Setup
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
# Set DATABASE_URL in ../.env or shell environment
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload --port 8000
```

### Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` (Vite proxies `/api` and `/health` to `http://localhost:8000`).

---

## 9. Docker Setup (Recommended)

Copy `.env.example` to `.env` (optional—Compose provides safe local development defaults), then run:

```bash
docker compose up --build
```

- **Frontend (Nginx)**: `http://localhost:3000`
- **Backend API & OpenAPI Docs**: `http://localhost:8000/docs`
- **Health Check**: `http://localhost:8000/health`
- **PostgreSQL 16**: `localhost:5432` (persisted in Docker volume `smart_roster_pgdata`)

To stop services **without deleting the database volume**:
```bash
docker compose down
```

---

## 10. Environment Variables

See [`.env.example`](.env.example) for the complete list:

| Variable | Purpose | Default / Example |
| --- | --- | --- |
| `DATABASE_URL` | PostgreSQL SQLAlchemy connection URL (`postgres://` auto-normalized to `postgresql+psycopg://`) | `postgresql+psycopg://smartroster:...@db:5432/smartroster` |
| `JWT_SECRET_KEY` | Signing secret for JWT access tokens (**override in production**) | Long random 64-char secret |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | JWT token lifetime | `720` |
| `CORS_ORIGINS` | Comma-separated allowed browser origins | `http://localhost:3000,http://localhost:5173` |
| `SEED_DEMO_DATA` | Run idempotent seed script on backend startup | `true` |
| `DEMO_ADMIN_PASSWORD` / `DEMO_OPS_PASSWORD` / `DEMO_POD_LEAD_PASSWORD` | Override seeded demo login passwords | Set via secret env vars in prod |
| `BACKEND_URL` | Target URL used by Nginx `/api` proxy (no trailing slash) | `http://backend:8000` (Compose) / `https://<backend>.onrender.com` (Render) |
| `NGINX_PORT` | Port Nginx listens on inside the frontend container | `80` (Compose) / `10000` (Render) |
| `PORT` | Port Uvicorn binds to (injected automatically by Render) | `8000` |

---

## 11. Database Migration Instructions

```bash
cd backend
alembic upgrade head       # Apply all pending migrations
alembic current            # Check current schema revision
alembic downgrade -1       # Roll back latest revision
alembic revision --autogenerate -m "describe change"
```

---

## 12. Sample Data Instructions

The seed script (`backend/app/seed.py`) is **idempotent** (safe to run multiple times; skips if users already exist) and creates:
- **5 Operational Pods** with **5 non-duplicated Pod Leads**
- **32 Employees** (fictional Indian names across pod leads, single-resource specialists, multi-resource teams, and cross-trained floaters)
- **4 Processes**: Customer Support (`CS`), Abandoned Cart Conversions (`ACC`), Retention (`RET`), Non-Delivery Report Management (`NDR`)
- **12 D2C Brands**: **10 Single-Resource (83.3%)** and **2 Multi-Resource (16.7%)**:
  - **Brand Alpha (Kayaara Botanicals)** — single resource (**Meera Menon**, `EMP-006`) managing CS (365-day), ACC (Mon–Sat), NDR (Mon–Fri). Deliberately seeded *without* a Sunday backup so you immediately see honest conflict detection (7-day requirement vs. 6-day max workweek) and backup recommendations.
  - **Brand Beta (VedaGlow Skincare)** — multi-resource (separate specialists: Kabir CS, Ishita ACC, Siddharth NDR + Neha cross-process backup).
  - **Brand Gamma (UrbanChai Foods)** — multi-resource (3 shared CS specialists with **weekday-specific min staffing**: 2 Mon–Fri, 1 Sat–Sun + Tanvi on Retention).
  - **Kinetix Nutrition** (`BRD-10`) — single-resource with 365-day CS **plus** a designated backup (`EMP-026`) to contrast directly against Brand Alpha.
- **Public & Brand-Specific Holidays** across 2026–2027 (including global Christmas/Republic Day/Diwali and a brand-specific holiday for `BRD-04` and `BRD-08`).
- **Approved, Pending, Rejected leaves & Comp-offs**.
- **Initial Master Roster** generated dynamically by `roster_engine.generate_monthly_roster()`.

---

## 13. Backend API Documentation

Interactive OpenAPI documentation is available at `/docs` (Swagger UI) and `/redoc`.

Core REST route groups:
- `/health` — DB connectivity health check (`200` / `503`)
- `/api/auth` — `login`, `me`, `change-password`, `users` (Admin)
- `/api/dashboard` — `summary`, `analytics`
- `/api/employees` — CRUD + search, filters, sorting, safe soft-deactivation
- `/api/pods`, `/api/brands`, `/api/processes` — CRUD
- `/api/assignments` — CRUD with overlapping-slot prevention
- `/api/operating-rules` — Brand-process calendars & weekday-specific minimum staffing
- `/api/availability` — Date-specific availability overrides & weekly-off rules
- `/api/leaves` — Requests, `approve`, `reject`, `cancel`, and `comp-offs`
- `/api/holidays` — Global and brand-specific holidays
- `/api/rosters` — `generate`, `validate`, `publish`, `regenerate-affected`, `backup-recommendations`, manual `entries` CRUD (with `dry_run` impact preview)
- `/api/coverage` — `summary`, `by-brand`, `by-process`
- `/api/conflicts` — Filterable list, detail, `resolve`
- `/api/reports/{type}` & `/api/reports/{type}/export?format=csv|xlsx`

---

## 14. Frontend Setup & Verification

```bash
cd frontend
npm install
npm run typecheck   # TypeScript verification
npm run lint        # ESLint
npm test            # Vitest + React Testing Library
npm run build       # Production build to dist/
```

---

## 15. Automated Testing

### Backend (Pytest)
```bash
cd backend
pytest --cov=app --cov-report=term-missing
```
Test suites cover:
- Organization CRUD, non-duplicated pod leads, soft deactivation, duplicate assignment rejection, and dynamic process creation.
- Shift compatibility matrix, 365-day vs Mon–Sat vs Mon–Fri calendars, brand-specific holidays, approved vs pending leaves, and comp-offs.
- Deterministic roster reproducibility, single-resource 365-day pigeonhole conflict blocking publish, backup addition resolving gaps, weekday-specific min staffing, and incompatible shift overlap detection.
- Mid-month single-resource unavailability (3 gaps + backup recommendations + controlled partial regeneration leaving other dates intact) and multi-resource continuity.
- API integration: JWT protection, Pod Lead RBAC enforcement, end-to-end generation, dashboard stats, dry-run edit preview, and CSV/Excel exports.

*(CI runs Pytest against a real **PostgreSQL 16** service container after running `alembic upgrade head`.)*

### Frontend (Vitest + React Testing Library)
```bash
cd frontend
npm test
```

---

## 16. Render Deployment (Step-by-Step + Current Free-Tier Limits)

> [!WARNING]
> Render runs **individual services**, not Docker Compose. Check current Render free-tier constraints before relying on free hosting:
> - **Free PostgreSQL expiration**: Free Render PostgreSQL databases **expire 30 days after creation** (with a 14-day grace period to upgrade or export data before deletion) and are capped at **1 GB SSD storage**.
> - **Free web service spin-down**: Free web services automatically **spin down after 15 minutes of inactivity** and experience a ~30–60 second cold start on the next request.
> - **Free monthly instance hours**: Render provides **750 free instance hours per workspace per calendar month** total across free web services; running 2 free web services 24/7 simultaneously would exhaust this quota mid-month if both stayed awake continuously.
> - **Always-on / backups / persistent DBs**: No-sleep uptime, automated PostgreSQL backups, and non-expiring databases require **paid Render plans**. Deployment is therefore *not* guaranteed to stay free indefinitely.

### Deploying via Render Blueprint (`render.yaml`)
1. Push this repository to GitHub (never commit `.env` or secrets).
2. Log in to [Render](https://dashboard.render.com/) → **New** → **Blueprint**.
3. Select your GitHub repository; Render reads [`render.yaml`](render.yaml) and provisions:
   - `smart-roster-db` (PostgreSQL, free plan)
   - `smart-roster-backend` (Docker web service using `backend/Dockerfile`, binding `$PORT`, running Alembic + seed on start)
   - `smart-roster-frontend` (Docker web service using `frontend/Dockerfile`, serving Nginx SPA and proxying `/api`)
4. Configure the `sync: false` environment variables:
   - On `smart-roster-backend`: set `CORS_ORIGINS` to your frontend URL (e.g., `https://smart-roster-frontend.onrender.com`), and set strong values for `DEMO_ADMIN_PASSWORD`, `DEMO_OPS_PASSWORD`, and `DEMO_POD_LEAD_PASSWORD`.
   - On `smart-roster-frontend`: set `BACKEND_URL` to your backend URL with **no trailing slash** (e.g., `https://smart-roster-backend.onrender.com`).
5. Trigger deploy and verify `https://<backend-url>/health` returns `{"status":"healthy","database":"connected"}`.
6. **Database Backup / Export**: Before day 30 on a free Render DB, export with:
   ```bash
   pg_dump "$EXTERNAL_DATABASE_URL" --no-owner --no-acl -Fc -f smart_roster_backup.dump
   ```

---

## 17. GitHub Actions CI/CD

Workflow file: [`.github/workflows/ci.yml`](.github/workflows/ci.yml)

Runs automatically on every push and pull request to `main`/`master`:
1. Installs frontend deps → `tsc --noEmit` → `eslint` → `vitest run` → `vite build`.
2. Spins up a PostgreSQL 16 service container → installs backend deps → `alembic upgrade head` → `ruff check` → `pytest --cov=app`.
3. Builds both production Docker images (`backend` and `frontend`).

To connect GitHub to Render securely without committing secrets, enable **Auto-Deploy** directly in each Render service's Settings tab (GitHub OAuth integration) or store a Render Deploy Hook URL in **GitHub Repository Secrets**.

---

## 18. Demo Credentials (Seeded for Evaluation)

| Role | Email | Default Local Password | Permissions |
| --- | --- | --- | --- |
| **Admin** | `admin@smartroster.app` | `Admin@123` | Full system & user account management |
| **Operations Manager** | `ops@smartroster.app` | `OpsManager@123` | Manage org, rules, leaves; generate, edit, validate & publish rosters |
| **Pod Lead** | `lead.aura@smartroster.app` | `PodLead@123` | View assigned pod schedules, availability, and coverage (read-only on scheduling actions) |

> Change these via environment variables before exposing any deployment publicly.

---

## 19. Screenshots

*(Add screenshots of the Dashboard, 5-view Roster Calendar, Conflict Detail & Backup Recommendations modal, and Reports export view after deploying or running locally via `docker compose up --build`.)*

---

## 20. Known Limitations

- The scheduler uses a **deterministic constraint-aware greedy algorithm**, not a global ILP/CP-SAT solver; while reproducible and fast, it does not mathematically guarantee a globally optimal schedule across all months.
- Authentication uses stateless JWT access tokens stored in `localStorage` without refresh-token rotation; for enterprise SSO environments, HTTP-only cookies and OIDC should be added.
- Notifications are currently in-app header alerts (open conflicts + pending leaves); email/Slack webhook alerts are not yet connected.
- Pod Lead filtering defaults to the lead's assigned pod on the Roster & Leaves views, but does not enforce tenant-level isolation across master catalog reads (`brands`/`processes`).

---

## Assessment Q&A (DataStraw Tech Internship)

### Q1. How did you model employees, brands, processes, pods and their relationships?
I modeled the domain using 18 normalized PostgreSQL tables managed via SQLAlchemy 2.x and Alembic. `pods` group `employees` via `employees.pod_id`, and `pods.pod_lead_id` references an existing `employees.id` (with a deferred circular foreign key) so pod leads are never duplicated. `employees`, `brands`, and `processes` connect through an explicit `assignments` association entity carrying `shift`, `responsibility_type` (`PRIMARY` or `BACKUP`), `effective_start_date`/`effective_end_date`, and `status`. Employee process capabilities are normalized separately in `employee_process_skills`, while **brand-process operating calendars** (`operating_rules`) are completely decoupled from **employee working rules** (`weekly_off_rules`, `employee_availability`, `leave_requests`, `comp_offs`). Global and brand-specific holidays use `holidays` + `holiday_brands`.

### Q2. How does your system generate a roster and determine whether it satisfies required constraints?
`backend/app/services/roster_engine.py` implements a deterministic constraint-aware greedy scheduler with zero randomness:
1. It loads active employees, brands, processes, effective assignments, operating rules, holidays, approved leaves, used comp-offs, and availability overrides.
2. It computes operating dates and required staffing (including weekday-specific overrides) for every `(brand, process)`.
3. For each date, it orders requirements **tightest-first** (fewest eligible employees → single-resource brands → highest staffing requirement → deterministic code tie-break).
4. It ranks eligible candidates (checking approved leave, unavailability, shift compatibility, daily slot cap, and weekly day cap) using a deterministic tuple: `(pref_off_penalty, consolidation_penalty, backup_penalty, week_days_count, weekend_penalty, total_days_count, total_slots_count, employee_code)`.
5. Every non-working employee-day gets an explicit `WEEKLY_OFF`, `LEAVE`, `COMP_OFF`, `HOLIDAY`, or `UNAVAILABLE` entry.
6. Finally, `validation_engine.validate_roster()` performs an independent audit pass over the saved entries to compute exact coverage `(covered_slots / total_required_slots) × 100` (excluding non-operating dates), emit categorized `scheduling_conflicts`, and downgrade any invalid roster to `DRAFT` so mandatory conflicts strictly block `publish`.

### Q3. How did you handle the difference between single-resource brands and brands with multiple employees?
Both use the **exact same relational schema** (`assignments`), avoiding brittle special-case tables. A brand's staffing model (`SINGLE_RESOURCE` vs `MULTI_RESOURCE`) is computed dynamically from its active `PRIMARY` employee count. In the scheduler:
- **Single-resource brands** receive scarcity priority, and **employee-day consolidation** gives a strong affinity bonus when an employee is already working a compatible shift (`GENERAL` + `GENERAL`) on the same brand that day—keeping CS, ACC, and NDR together rather than scattering a dedicated specialist's weekly offs across different days.
- **Multi-resource brands** (e.g., Brand Beta with split processes + backup, Brand Gamma with 3 shared CS specialists and weekday-specific minimum staffing) naturally spread work across eligible teammates based on fairness metrics (`week_days_count`, `weekend_penalty`, `total_days_count`).

### Q4. What happens when an employee manages all processes for a brand but becomes unavailable on a required working day?
When a dedicated specialist (e.g., Meera Menon on Brand Alpha covering CS, ACC, and NDR) is marked unavailable or has leave approved:
1. Immediate draft revalidation flags all affected brand-process slots as `AVAILABILITY_CHANGE_GAP` / `NO_AVAILABLE_EMPLOYEE` (`CRITICAL`, mandatory).
2. Calling `POST /api/rosters/{id}/regenerate-affected` inspects **only the affected date(s)** without rewriting the rest of the month.
3. It removes the employee's invalidated working entries, inserts an explicit `UNAVAILABLE`/`LEAVE` entry, recalculates coverage across all 3 processes, and calls `recommend_backups()` to rank eligible backup candidates (prioritizing designated `BACKUP` assignments → free `PRIMARY` → same-brand skilled → same-pod skilled → cross-pod skilled).
4. In preview mode (`apply_changes=false`), managers inspect gaps and ranked candidates first; in apply mode (`apply_changes=true`), top eligible backups can be assigned with `source='PARTIAL_REGEN'` and any remaining unfilled slots stay explicitly flagged as critical conflicts.

### Q5. How does your system handle conflicting requirements or insufficient staffing?
It **never silently fabricates invalid coverage or hides impossibilities**. Every conflict carries `is_mandatory`, `severity` (`CRITICAL`/`HIGH`/`MEDIUM`/`LOW`), a concrete description, and a `suggested_resolution` with ranked backup suggestions.
- **Mandatory constraint vs. soft preference**: If an employee's preferred weekly-off falls on a required coverage day and no alternative exists, the scheduler assigns them and emits a **non-mandatory** `PREFERENCE_VIOLATION` warning. Pending leaves emit `PENDING_LEAVE_RISK` warnings without blocking allocation.
- **Unresolvable mandatory conflict** (e.g., Brand Alpha requiring 7-day CS coverage with 1 assigned employee capped at 6 working days/week): The system grants the rest day, leaves Sunday explicitly uncovered, emits a `CRITICAL` conflict explaining the gap, recommends skilled backup candidates, and blocks `/publish` with HTTP `409 Conflict` until resolved.

### Q6. Which parts did you automate and which did you leave under human control? Why?
- **Automated**: Calendar/holiday evaluation, deterministic draft roster generation, weekly-off fairness balancing, multi-process consolidation, coverage arithmetic, conflict detection, backup candidate ranking, and immediate revalidation on rule/leave/availability changes. These are repetitive, error-prone calculations where consistency matters most.
- **Under human control**: Leave approval/rejection, choosing whether to accept a soft preference override, confirming manual roster edits (after dry-run impact preview), deciding whether to auto-fill suggested backups during mid-month disruptions, acknowledging/resolving conflicts, and **publishing** the final roster. Operational trade-offs (client SLA commitments, employee burnout context, ad-hoc skill readiness) require human accountability.

### Q7. If the company doubled its team and brand count, what would you change about your solution?
1. **Replace greedy scheduling with a constraint solver** (Google OR-Tools CP-SAT) running asynchronously via Celery/RQ workers with Redis so multi-constraint optimization handles 100+ employees and complex shift rotations cleanly.
2. **Batch/cache `recommend_backups()` inside `validate_roster()`**: Currently it queries per gap slot; moving lookups into in-memory dicts per validation pass keeps validation sub-second even at 10× scale.
3. **Database optimizations**: Partition or index `roster_entries` by `(year, month)` / `roster_id`, use SQLAlchemy bulk inserts (`insert().values()`), and add read replicas / materialized coverage views for executive dashboards.
4. **Pagination & virtualization**: Server-side cursor pagination on roster matrix APIs and virtualized table rendering (`@tanstack/react-virtual`) in the browser.
5. **Observability & multi-pod RBAC**: Add tenant/pod-scoped row filtering and structured OpenTelemetry metrics.

### Q8. If you had one additional week to work on this, what would you improve first?
1. **In-memory batched conflict validation & OR-Tools CP-SAT option** alongside the greedy engine so managers can compare "Fast Greedy" vs. "Optimal Solver" roster plans side-by-side.
2. **True conflict-resolution workflow & swap tool** enabling one-click two-employee shift swaps with automatic mutual impact preview.
3. **Email/Slack notifications** triggered when published rosters change or leaves create coverage gaps, plus an employee self-service view.
4. **Playwright E2E tests** exercising the live Docker Compose stack (PostgreSQL + FastAPI + Nginx + React) end-to-end.
5. **Refresh-token auth with HTTP-only cookies** and granular audit diff views for every roster version.
