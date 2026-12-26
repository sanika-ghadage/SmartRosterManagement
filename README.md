<div align="center">

# ⚡ Smart Roster Management System

**The Constraint-Aware Workforce Scheduling & Coverage Intelligence Platform**

[![Live Demo](https://img.shields.io/badge/LIVE%20DEMO-VISIT%20NOW-000000?style=for-the-badge&logo=render&logoColor=white)](https://smart-roster-frontend-cuc7.onrender.com)
[![Scheduling Engine](https://img.shields.io/badge/SCHEDULER-DETERMINISTIC-7C3AED?style=for-the-badge&logo=fastapi&logoColor=white)](#5-architecture-diagram)
[![Workforce Scale](https://img.shields.io/badge/WORKFORCE-32%2B%20STAFF%20%C2%B7%2012%20BRANDS-059669?style=for-the-badge&logo=googleanalytics&logoColor=white)](#12-sample-data--assessment-scenarios)
<br/>
[![React 18](https://img.shields.io/badge/REACT%2018-111827?style=for-the-badge&logo=react&logoColor=61DAFB)](frontend/src/App.tsx)
[![TypeScript](https://img.shields.io/badge/TYPESCRIPT-3178C6?style=for-the-badge&logo=typescript&logoColor=white)](frontend/tsconfig.json)
[![Tailwind CSS](https://img.shields.io/badge/TAILWIND%20CSS-0D9488?style=for-the-badge&logo=tailwindcss&logoColor=white)](frontend/tailwind.config.js)
[![FastAPI](https://img.shields.io/badge/FASTAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](backend/app/main.py)
[![PostgreSQL](https://img.shields.io/badge/POSTGRESQL-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](backend/alembic/versions/0001_initial_schema.py)
[![Docker](https://img.shields.io/badge/DOCKER-2496ED?style=for-the-badge&logo=docker&logoColor=white)](docker-compose.yml)
[![CI/CD](https://img.shields.io/github/actions/workflow/status/sanika-ghadage/SmartRosterManagement/ci.yml?branch=main&style=for-the-badge&logo=githubactions&logoColor=white&label=CI%2FCD)](https://github.com/sanika-ghadage/SmartRosterManagement/actions)

*Solving multi-brand scheduling complexity, preventing silent coverage gaps, and protecting single-resource D2C accounts through deterministic optimization, live conflict detection, and controlled partial regeneration.*

---

[Live Application](https://smart-roster-frontend-cuc7.onrender.com) · [GitHub Repository](https://github.com/sanika-ghadage/SmartRosterManagement) · [Demo Credentials](#18-demo-credentials) · [Render Setup](#16-render-deployment-step-by-step--free-tier-limits)

</div>

---

> [!NOTE]
> **Cold Start Notice:** The live deployment runs on Render's free tier, which automatically spins down after 15 minutes of inactivity. If the app was asleep, the first request may take **30–60 seconds** to wake up.

### At a Glance

| Metric | Live Seeded State & Architecture |
| --- | --- |
| **Workforce & Teams** | **32** active employees across **5** operational pods with **5** unique, non-duplicated pod leads |
| **Client Portfolio** | **12** D2C brands — **10 Single-Resource (83.3%)** & **2 Multi-Resource (16.7%)** |
| **Operational Queues** | **4** default processes (`CS`, `ACC`, `RET`, `NDR`) + dynamic process creation via UI/API |
| **Database Model** | **18** normalized PostgreSQL tables managed via SQLAlchemy 2.x & Alembic |
| **Scheduling Guarantee** | Deterministic constraint-aware greedy engine — reproducible output, zero silent violations |
| **Automated Verification** | **23** Pytest unit/integration tests + **8** Vitest UI tests + Ruff, ESLint & `tsc` checks |

<details>
<summary><strong>Table of Contents (20 Sections)</strong></summary>

1. [Project Overview](#1-project-overview)
2. [Problem Statement](#2-problem-statement)
3. [Features](#3-features)
4. [Technology Stack](#4-technology-stack)
5. [Architecture Diagram](#5-architecture-diagram)
6. [Database Schema Diagram](#6-database-schema-diagram)
7. [Project Directory Structure](#7-project-directory-structure)
8. [Local Installation (Without Docker)](#8-local-installation-without-docker)
9. [Docker Setup (Recommended)](#9-docker-setup-recommended)
10. [Environment Variables](#10-environment-variables)
11. [Database Migration Instructions](#11-database-migration-instructions)
12. [Sample Data & Assessment Scenarios](#12-sample-data--assessment-scenarios)
13. [Backend API Documentation](#13-backend-api-documentation)
14. [Frontend Setup & Verification](#14-frontend-setup--verification)
15. [Automated Testing](#15-automated-testing)
16. [Render Deployment (Step-by-Step + Free-Tier Limits)](#16-render-deployment-step-by-step--free-tier-limits)
17. [GitHub Actions CI/CD](#17-github-actions-cicd)
18. [Demo Credentials](#18-demo-credentials)
19. [Live Application & Screenshots](#19-live-application--screenshots)
20. [Known Limitations](#20-known-limitations)


</details>

---

## 1. Project Overview

The **Smart Roster Management System** solves the operational scheduling problem of managing 30+ customer experience and operations specialists across heterogeneous D2C brands—where ~80% of accounts rely on a single dedicated specialist covering multiple processes, while larger multi-resource brands split or share queues with independent working calendars, holiday rules, weekly-off policies, and day-specific minimum staffing.

Rather than functioning as a static calendar or spreadsheet wrapper, the application pairs a **FastAPI + SQLAlchemy 2.x + PostgreSQL** backend with:
- A **deterministic constraint-aware scheduling engine** (`backend/app/services/roster_engine.py`)
- An independent **coverage validation & conflict detection engine** (`backend/app/services/validation_engine.py`)
- **Dry-run impact previews** before saving manual edits
- **Targeted affected-date partial regeneration** with ranked backup recommendations
- A clean, responsive **React 18 + TypeScript + Tailwind CSS** operations dashboard

---

## 2. Problem Statement

Growing CX/operations teams managing D2C brands run into four compounding failure modes when scheduling manually:

| Operational Challenge | Why Spreadsheets Fail | How Smart Roster Solves It |
| --- | --- | --- |
| **Asymmetric Account Staffing** | Single-resource brands risk full-brand blackouts on rest days, while multi-resource brands split/share queues unevenly. | Unified `assignments` model (`PRIMARY`/`BACKUP`) with multi-process consolidation and scarcity-first greedy allocation. |
| **Mixed Process Calendars** | Within one brand, `CS` may run 365 days/year, `ACC` Mon–Sat (holidays off), and `NDR` Mon–Fri (holidays off). | Independent per-`(brand, process)` `operating_rules` with weekday-specific `min_staffing` overrides and global/brand holidays. |
| **Mandatory Rules vs. Preferences** | Preferred offs or pending leaves get confused with hard constraints, silently producing invalid schedules. | Mandatory violations (`APPROVED` leave, unavailability, shift clashes, gaps) block publishing (`HTTP 409`), while soft preferences emit low-severity warnings. |
| **Mid-Month Disruptions** | One employee falling sick forces managers to manually audit every brand and date. | `regenerate-affected` revalidates only affected dates, flags all impacted slots, ranks eligible backups, and protects other dates in the month. |

---

## 3. Features

### Core Workforce & Configuration
- **Operations Dashboard**: 10 live PostgreSQL-computed KPI cards, 6 interactive Recharts analytics visualizations, and clickable operational alert cards.
- **Employee Management**: Complete CRUD, process skills, preferred/secondary weekly offs, daily/weekly capacity caps, search, multi-facet filters (pod, brand, process, status), sorting, and automatic soft-deactivation when roster history exists.
- **Pods & Teams**: Manage operational pods with validated, non-duplicated pod leads and pod-level coverage views.
- **Brands & Dynamic Processes**: CRUD for D2C brands and configurable operational processes (`CS`, `ACC`, `RET`, `NDR`, plus any custom process added via UI without code changes).
- **Resource Allocations (Assignments)**: Many-to-many employee–brand–process assignments supporting `PRIMARY` and `BACKUP` roles, shift assignments, effective date windows, inline editing, and duplicate/overlap prevention.

### Calendars, Scheduling & Validation
- **Operating Rules & Weekly-Off Rules**: Configure `365-Day`, `Daily (excl. Holidays)`, `Mon–Sat`, `Mon–Fri`, or `Custom Weekdays`, day-by-day minimum staffing overrides (`Mon`–`Sun`), and decoupled employee weekly-off patterns (`COVERAGE_FIRST`, `FIXED`, `ROTATING`).
- **Leave, Comp-Off & Availability Management**: Leave approval workflow where **only approved leaves block allocation** and pending leaves surface as planning-risk warnings, paired with a monthly **Leave Calendar** grid, comp-off tracking, and date-specific availability overrides.
- **Public & Brand-Specific Holidays**: Global and brand-scoped holidays honoring each process's `operate_on_holidays` setting.
- **Deterministic Roster Generation**: Reproducible monthly roster generation with employee-day coherent weekly offs, multi-process shift consolidation, fairness balancing, and explicit non-working status entries.
- **Manual Editing with Live Impact Preview**: Dry-run validation preview showing coverage before/after, newly introduced conflicts, resolved conflicts, and persistent audit logs (`roster_change_logs`).
- **Affected-Date Revalidation & Backup Recommendations**: Preview or apply targeted recovery for mid-month unavailability with scored backup suggestions.

### Views, Reporting & Access Control
- **5 Stakeholder Roster Views**: Company-Wide, Pod-Wise, Brand-Wise, Process-Wise, and Employee-Wise monthly schedules with clear status badges (`WORKING`, `WEEKLY_OFF`, `LEAVE`, `HOLIDAY`, `COMP_OFF`, `GAP/UA`).
- **8 Reports & Exports**: Attendance Summary, Brand Coverage, Process Staffing, Pod Workload, Weekly-Off Distribution, Leave Summary, Conflict & Gap Report, and Full Monthly Roster exportable to **CSV** and **Excel (`.xlsx`)**.
- **Role-Based Access Control (JWT + bcrypt)**: `ADMIN`, `OPERATIONS_MANAGER`, and `POD_LEAD` (with strict pod-scoped roster visibility).

---

## 4. Technology Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, React Router, TanStack Query, Axios, Recharts, Lucide React, React Hook Form, Zod |
| **Backend** | Python 3.12+, FastAPI, SQLAlchemy 2.x, Pydantic v2, Alembic, psycopg3, PyJWT, bcrypt, openpyxl, Uvicorn |
| **Database** | PostgreSQL 16 / 18 (Docker Compose, Render Managed PostgreSQL, and CI — never SQLite in production) |
| **Testing & Quality** | Pytest (`pytest-cov`), Vitest, React Testing Library, Ruff, ESLint, TypeScript (`tsc`) |
| **DevOps & Hosting** | Docker (multi-stage builds, non-root backend), Docker Compose, Nginx reverse proxy, GitHub Actions CI/CD, Render Blueprint (`render.yaml`) |

---

## 5. Architecture Diagram

```mermaid
flowchart LR
    Browser["Browser<br/>(React 18 + Vite SPA)"]
    Nginx["Nginx Container<br/>(Static SPA + /api Reverse Proxy)"]
    API["FastAPI Backend<br/>(Uvicorn, JWT RBAC, Pydantic v2)"]
    Engine["Scheduling Engine<br/>(roster_engine.py)"]
    Validator["Validation Engine<br/>(validation_engine.py)"]
    Reports["Reporting Service<br/>(CSV & openpyxl XLSX)"]
    PG[("PostgreSQL 16/18<br/>(18 Normalized Tables)")]

    Browser -->|HTTPS| Nginx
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

**18 Normalized Tables:** `users`, `pods`, `employees`, `brands`, `processes`, `employee_process_skills`, `assignments`, `operating_rules`, `weekly_off_rules`, `employee_availability`, `holidays`, `holiday_brands`, `leave_requests`, `comp_offs`, `rosters`, `roster_entries`, `scheduling_conflicts`, `roster_change_logs`.

---

## 7. Project Directory Structure

```text
Smart Roster Management System/
├── backend/
│   ├── alembic/                  # Database migrations (0001_initial_schema.py)
│   ├── alembic.ini
│   ├── app/
│   │   ├── api/                  # Thin FastAPI REST routers (15 modules)
│   │   ├── core/                 # bcrypt/JWT security, RBAC deps, domain exceptions
│   │   ├── models/               # SQLAlchemy 2.x ORM models (user, organization, calendar, roster)
│   │   ├── schemas/              # Pydantic v2 request/response schemas & validators
│   │   ├── services/             # roster_engine, validation_engine, reports, CRUD services
│   │   ├── config.py             # Environment settings & Render postgres:// normalization
│   │   ├── database.py           # SQLAlchemy engine & session factory
│   │   ├── main.py               # FastAPI app, CORS, error handlers, /health
│   │   └── seed.py               # Idempotent realistic Indian D2C dataset
│   ├── tests/                    # Pytest unit, scheduling & API integration tests
│   ├── Dockerfile                # Python 3.12-slim non-root production image
│   ├── entrypoint.sh             # Runs migrations, optional seed & Uvicorn ($PORT)
│   └── requirements.txt          # Pinned backend dependencies
├── frontend/
│   ├── src/
│   │   ├── api/                  # Axios client & typed endpoint wrappers
│   │   ├── components/           # Layout, ProtectedRoute, reusable UI & EntryEditModal
│   │   ├── contexts/             # AuthContext & ToastContext
│   │   ├── pages/                # 14 full application pages
│   │   ├── test/                 # Vitest + React Testing Library test suites
│   │   ├── types/                # TypeScript domain interfaces
│   │   └── utils/                # Date, calendar & formatting helpers
│   ├── Dockerfile                # Multi-stage Node 22 build -> Nginx 1.27 Alpine
│   ├── nginx.conf.template       # SPA fallback routing + /api & /health proxy
│   └── package.json
├── .github/workflows/ci.yml      # CI/CD: typecheck, lint, test, PG16 & Docker builds
├── docker-compose.yml            # Local full-stack orchestration (db + backend + frontend)
├── render.yaml                   # Render Blueprint (PostgreSQL + backend + frontend)
├── .env.example                  # Documented environment variable template
└── README.md
```

---

## 8. Local Installation (Without Docker)

### Prerequisites
- Python **3.12+**
- Node.js **20+** (LTS)
- PostgreSQL **15+** running locally

### 1. Backend Setup
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
# Copy ../.env.example -> ../.env and set DATABASE_URL to your local PostgreSQL instance
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` (Vite automatically proxies `/api` and `/health` to `http://127.0.0.1:8000`).

---

## 9. Docker Setup (Recommended)

Copy [`.env.example`](.env.example) to `.env` (optional—Compose includes safe local defaults), then build and start the full stack:

```bash
docker compose up --build
```

| Service | URL / Port | Notes |
| --- | --- | --- |
| **Frontend (Nginx)** | `http://localhost:3000` | Production React bundle + `/api` reverse proxy |
| **Backend API & Docs** | `http://localhost:8000/docs` | FastAPI Swagger UI & `/health` endpoint |
| **PostgreSQL 16** | `localhost:5432` | Persisted in Docker volume `smart_roster_pgdata` |

Stop containers **without deleting the database volume**:
```bash
docker compose down
```

---

## 10. Environment Variables

See [`.env.example`](.env.example) for the complete template. Never commit `.env` or real secrets.

| Variable | Purpose | Example / Default |
| --- | --- | --- |
| `DATABASE_URL` | PostgreSQL SQLAlchemy URL (`postgres://` auto-normalized to `postgresql+psycopg://`) | `postgresql+psycopg://smartroster:...@db:5432/smartroster` |
| `JWT_SECRET_KEY` | Signing secret for JWT tokens (**override in production**) | Long random 64-character secret |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | JWT access token lifetime | `720` |
| `CORS_ORIGINS` | Comma-separated allowed browser origins | `http://localhost:3000,http://localhost:5173` |
| `SEED_DEMO_DATA` | Run idempotent seed script on container startup | `true` |
| `DEMO_ADMIN_PASSWORD` / `DEMO_OPS_PASSWORD` / `DEMO_POD_LEAD_PASSWORD` | Passwords for the 3 seeded evaluation accounts | Set via secret environment variables |
| `BACKEND_URL` | Target URL used by Nginx `/api` proxy (**no trailing slash**) | `http://backend:8000` (Compose) / `https://<backend>.onrender.com` (Render) |
| `NGINX_PORT` | Port Nginx listens on inside the frontend container | `80` (Compose) / `10000` (Render) |
| `PORT` | Port Uvicorn binds to (injected automatically by Render) | `8000` |

---

## 11. Database Migration Instructions

```bash
cd backend
alembic upgrade head                           # Apply all pending migrations
alembic current                                # Inspect active schema revision
alembic downgrade -1                           # Roll back the latest revision
alembic revision --autogenerate -m "message"   # Generate a new migration
```

---

## 12. Sample Data & Assessment Scenarios

`backend/app/seed.py` is **idempotent** (skips cleanly if users already exist) and populates a realistic fictional Indian D2C operations dataset:
- **5 Operational Pods** (`Aura`, `Pulse`, `Nova`, `Zenith`, `Vertex`) with **5 unique Pod Leads**
- **32 Employees** (pod leads, single-resource specialists, multi-resource team members, and cross-trained floaters)
- **4 Processes**: Customer Support (`CS`), Abandoned Cart Conversions (`ACC`), Retention (`RET`), Non-Delivery Report Management (`NDR`)
- **12 D2C Brands**: **10 Single-Resource (83.3%)** & **2 Multi-Resource (16.7%)**
- **9 Holidays** (2026–2027 national/company + brand-specific holiday for `BRD-04` and `BRD-08`)
- **8 Leave Requests** (approved, pending, rejected) + **3 Comp-Offs**
- **Initial Master Roster** generated dynamically via `roster_engine.generate_monthly_roster()`

### Built-in Demonstration Scenarios

| Scenario | How to Observe in the App |
| --- | --- |
| **1. Org-wide Monthly Roster** | Open **Roster Calendar** to inspect the full seeded monthly roster across 32 employees & 12 brands. |
| **2. Single-Resource Brand** | Filter by **Brand Alpha (`BRD-ALPHA`)**: **Meera Menon (`EMP-006`)** handles `CS` (365d), `ACC` (Mon–Sat), and `NDR` (Mon–Fri). |
| **3. Single-Resource Unavailability** | In **Coverage & Conflicts**, select `Meera Menon` + a weekday (e.g., `2026-12-16`) → **Preview Impact** flags all **3 gaps** (`CS`, `ACC`, `NDR`). |
| **4. Backup Recommendations** | Same preview ranks eligible backups (`Aarav Sharma`, same-pod & cross-pod skilled associates) with workload scores. |
| **5. Multi-Resource Continuity** | Filter **Brand Beta** (split processes + backup) or **Brand Gamma** (3 shared `CS` specialists; `2` Mon–Fri, `1` Sat–Sun). |
| **6. Weekly-Off Rule Change** | Open **Settings → Weekly-Off Rules**, edit an employee's pattern or preferred day, and watch draft rosters revalidate immediately. |
| **7. Manual Edit + Conflict Detection** | Click any tile in **Roster Calendar**, modify shift/status, and click **Preview Impact** to see coverage & conflict deltas before saving. |
| **8. Holiday & Sunday Rules** | Compare **Brand Alpha `CS`** (open Sundays & Dec 25) vs. **`ACC`/`NDR`** (closed) and `BRD-04`/`BRD-08` on brand holiday Dec 31. |
| **9. Invalid Roster Publish Guard** | Brand Alpha intentionally has no Sunday `CS` backup, emitting critical gaps and locking **Publish (Blocked)** (`HTTP 409`). |
| **10. Validated Roster Ready to Publish** | Assign an eligible backup to uncovered slots (contrast with **Kinetix Nutrition**, `BRD-10`, which already has backup `EMP-026`) → 0 mandatory conflicts unlocks publishing. |

---

## 13. Backend API Documentation

Interactive Swagger UI (`/docs`) and ReDoc (`/redoc`) are exposed directly by FastAPI.

| Endpoint Group | Capabilities |
| --- | --- |
| `GET /health` | Live PostgreSQL connectivity probe (`200` / `503`) |
| `/api/auth` | `login`, `me`, `change-password`, `users` (`ADMIN` only) |
| `/api/dashboard` | `summary` (10 KPIs), `analytics` (6 datasets + operational alerts) |
| `/api/employees` | CRUD, search, multi-filter, sort, safe soft-deactivation (`DELETE`) |
| `/api/pods`, `/api/brands`, `/api/processes` | Full CRUD including active pod-lead validation |
| `/api/assignments` | CRUD with overlap check & automatic operating-rule bootstrap |
| `/api/operating-rules` | Per-`(brand, process)` calendars & day-specific `weekday_min_staffing` |
| `/api/availability` | Date overrides & employee `weekly-off-rules` upsert |
| `/api/leaves` | Request creation, `approve`, `reject`, `cancel`, and `comp-offs` |
| `/api/holidays` | Global & brand-scoped holiday CRUD |
| `/api/rosters` | `generate`, `validate`, `publish`, `regenerate-affected`, `backup-recommendations`, manual `entries` CRUD (`dry_run` preview) |
| `/api/coverage` | `summary`, `by-brand`, `by-process` |
| `/api/conflicts` | Filterable conflicts, inspection, and `resolve` |
| `/api/reports/{type}` | 8 report previews + `/export?format=csv\|xlsx` downloads |

---

## 14. Frontend Setup & Verification

```bash
cd frontend
npm install
npm run typecheck   # tsc -p tsconfig.app.json --noEmit
npm run lint        # ESLint
npm test            # Vitest + React Testing Library
npm run build       # tsc -b && vite build -> dist/
```

---

## 15. Automated Testing

### Backend (Pytest + Ruff)
```bash
cd backend
ruff check app tests
pytest --cov=app --cov-report=term-missing
```
- **23/23 passing tests** across organization CRUD & soft deactivation, shift compatibility, operating calendars & brand-specific holidays, approved vs. pending leaves & comp-offs, deterministic roster reproducibility, pigeonhole publish-blocking, weekday-specific min staffing, mid-month single- & multi-resource unavailability, strict Pod Lead RBAC scoping, validation errors, and CSV/Excel exports.
- CI executes the entire suite against a real **PostgreSQL 16** service container after `alembic upgrade head`.

### Frontend (Vitest + React Testing Library)
```bash
cd frontend
npm test
```
- **4 test files / 8 passing tests** covering Login validation & quick fill, Employee table & form validation, all 5 Roster Calendar views & Conflict display, plus weekday staffing overrides, Weekly-Off Rules, Assignment Edit modal, and Leave Calendar grid.

---

## 16. Render Deployment (Step-by-Step + Free-Tier Limits)

> [!WARNING]
> Render builds **individual services**, not Docker Compose. Keep these current Render free-tier constraints in mind:
> - **Free PostgreSQL expiration:** Free Render PostgreSQL databases **expire 30 days after creation** (with a 14-day grace period to upgrade or export data) and are capped at **1 GB SSD storage**.
> - **Auto spin-down:** Free web services **spin down after 15 minutes of inactivity** and take ~30–60 seconds to cold-start on the next request.
> - **Monthly instance hours:** Render grants **750 free instance hours per workspace per calendar month** across free web services; always-on uptime and non-expiring databases require paid plans. Deployment is not guaranteed to stay free indefinitely.

### Blueprint Deployment (`render.yaml`)
1. Push this repository to GitHub (keep `.env` untracked).
2. In [Render Dashboard](https://dashboard.render.com/) → **New +** → **Blueprint**, connect your repository; [`render.yaml`](render.yaml) provisions `smart-roster-db`, `smart-roster-backend`, and `smart-roster-frontend`.
3. Fill in the `sync: false` environment variables:
   - **`smart-roster-backend`**: set `CORS_ORIGINS` to your frontend Render URL (e.g., `https://smart-roster-frontend-cuc7.onrender.com`), plus `DEMO_ADMIN_PASSWORD`, `DEMO_OPS_PASSWORD`, and `DEMO_POD_LEAD_PASSWORD`.
   - **`smart-roster-frontend`**: set `BACKEND_URL` to your backend Render URL **with no trailing slash** (e.g., `https://smart-roster-backend-xxxx.onrender.com`).
4. Verify `https://<frontend-or-backend-url>/health` returns `{"status":"healthy","database":"connected"}`.
5. **Database Backup:** Before day 30 on a free Render DB, export with:
   ```bash
   pg_dump "$EXTERNAL_DATABASE_URL" --no-owner --no-acl -Fc -f smart_roster_backup.dump
   ```

---

## 17. GitHub Actions CI/CD

Workflow: [`.github/workflows/ci.yml`](.github/workflows/ci.yml)

Triggered automatically on every push and pull request to `main` / `master`:
1. **Frontend job:** `npm ci || npm install` → `npm run typecheck` → `npm run lint` → `npm test` → `npm run build`.
2. **Backend job (PostgreSQL 16 service container):** `pip install -r requirements.txt` → `alembic upgrade head` → `ruff check app tests` → `pytest --cov=app --cov-report=term-missing`.
3. **Docker job (after both pass):** builds both production images (`./backend` and `./frontend`).

Connect GitHub to Render securely via Render's native GitHub Auto-Deploy integration or by storing a Render Deploy Hook URL in **GitHub Repository Secrets**.

---

## 18. Demo Credentials

| Role | Email | Default Local Password | Access Scope |
| --- | --- | --- | --- |
| **Admin** | `admin@smartroster.app` | `Admin@123` | Full system configuration & user management |
| **Operations Manager** | `ops@smartroster.app` | `OpsManager@123` | Manage org, rules, leaves; generate, edit, validate & publish rosters |
| **Pod Lead** | `lead.aura@smartroster.app` | `PodLead@123` | Pod-scoped schedule, availability & coverage visibility (read-only on scheduling actions) |

> Override these via `DEMO_*_PASSWORD` environment variables before public deployment.

---

## 19. Live Application & Screenshots

- **Live Deployed App:** https://smart-roster-frontend-cuc7.onrender.com
- **Key Views Available Live:**
  1. **Dashboard (`/`)** — 10 live KPIs, 6 Recharts visualizations, clickable alerts
  2. **Roster Calendar (`/roster`)** — 5 stakeholder tabs (`Company`, `Pod`, `Brand`, `Process`, `Employee`) & dry-run manual edit preview
  3. **Coverage & Conflicts (`/conflicts`)** — Mandatory vs. soft warnings, ranked backups & affected-date partial regeneration
  4. **Reports (`/reports`)** — 8 database-backed reports with CSV & `.xlsx` downloads

<img width="1916" height="845" alt="Screenshot 2026-12-26 215016" src="https://github.com/user-attachments/assets/059587b4-fe93-471d-b889-af9ec0b990b1" />

<img width="1917" height="907" alt="Screenshot 2026-12-26 214525" src="https://github.com/user-attachments/assets/7acb5aa1-8762-47f4-a4bf-246cd96728f3" />

<img width="1917" height="912" alt="Screenshot 2026-12-26 214546" src="https://github.com/user-attachments/assets/fc2102b2-cee6-4e14-9bf9-90068a590830" />

---

## 20. Known Limitations

- The scheduler uses a **deterministic constraint-aware greedy algorithm**, not a global ILP/CP-SAT solver; while fast and reproducible, it does not mathematically guarantee global optimality across all months.
- Authentication uses stateless JWT access tokens in `localStorage` without refresh-token rotation; enterprise SSO environments would benefit from HTTP-only cookies and OIDC.
- Notifications are surfaced as in-app header alerts (open conflicts + pending leaves); email/Slack webhook notifications are not yet integrated.
- Pod Leads are strictly scoped to their assigned pod on `GET /api/rosters/{id}` (`HTTP 403` on cross-pod requests) and `GET /api/leaves`, while shared master catalog reads (`brands`, `processes`) remain organization-wide.

---
