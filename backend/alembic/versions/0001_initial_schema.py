"""Initial Smart Roster Management System schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-23
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "pods",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(32), nullable=False, unique=True),
        sa.Column("name", sa.String(120), nullable=False, unique=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("pod_lead_id", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_pods_id", "pods", ["id"])
    op.create_index("ix_pods_code", "pods", ["code"], unique=True)

    op.create_table(
        "employees",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("employee_code", sa.String(32), nullable=False, unique=True),
        sa.Column("full_name", sa.String(150), nullable=False),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("phone", sa.String(32), nullable=True),
        sa.Column("department", sa.String(100), nullable=False, server_default="Operations"),
        sa.Column("designation", sa.String(100), nullable=False, server_default="CX Associate"),
        sa.Column("pod_id", sa.Integer(), sa.ForeignKey("pods.id", ondelete="SET NULL"), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("joining_date", sa.Date(), nullable=False),
        sa.Column("employment_type", sa.String(24), nullable=False, server_default="FULL_TIME"),
        sa.Column("preferred_weekly_off", sa.Integer(), nullable=False, server_default="6"),
        sa.Column("secondary_weekly_off", sa.Integer(), nullable=True),
        sa.Column("max_assignments_per_day", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("max_working_days_per_week", sa.Integer(), nullable=False, server_default="6"),
        sa.Column("availability_status", sa.String(24), nullable=False, server_default="AVAILABLE"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_employees_id", "employees", ["id"])
    op.create_index("ix_employees_employee_code", "employees", ["employee_code"], unique=True)
    op.create_index("ix_employees_full_name", "employees", ["full_name"])
    op.create_index("ix_employees_email", "employees", ["email"], unique=True)
    op.create_index("ix_employees_pod_active", "employees", ["pod_id", "is_active"])

    # Deferred circular foreign key from pods.pod_lead_id -> employees.id
    with op.batch_alter_table("pods") as batch_op:
        batch_op.create_foreign_key(
            "fk_pods_pod_lead_id",
            "employees",
            ["pod_lead_id"],
            ["id"],
            ondelete="SET NULL",
        )

    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("full_name", sa.String(150), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(32), nullable=False, server_default="OPERATIONS_MANAGER"),
        sa.Column("employee_id", sa.Integer(), sa.ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, unique=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_users_id", "users", ["id"])
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "brands",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(32), nullable=False, unique=True),
        sa.Column("name", sa.String(150), nullable=False, unique=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("industry", sa.String(100), nullable=False, server_default="D2C Retail"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_brands_id", "brands", ["id"])
    op.create_index("ix_brands_code", "brands", ["code"], unique=True)
    op.create_index("ix_brands_name", "brands", ["name"], unique=True)

    op.create_table(
        "processes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(32), nullable=False, unique=True),
        sa.Column("name", sa.String(150), nullable=False, unique=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("default_calendar_type", sa.String(32), nullable=False, server_default="MON_SAT_NO_HOLIDAYS"),
        sa.Column("default_min_staffing", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("default_shift", sa.String(24), nullable=False, server_default="GENERAL"),
        sa.Column("required_skills", sa.JSON(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_processes_id", "processes", ["id"])
    op.create_index("ix_processes_code", "processes", ["code"], unique=True)

    op.create_table(
        "employee_process_skills",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("employee_id", sa.Integer(), sa.ForeignKey("employees.id", ondelete="CASCADE"), nullable=False),
        sa.Column("process_id", sa.Integer(), sa.ForeignKey("processes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("proficiency_level", sa.String(24), nullable=False, server_default="PROFICIENT"),
        sa.UniqueConstraint("employee_id", "process_id", name="uq_employee_process_skill"),
    )
    op.create_index("ix_employee_process_skills_employee_id", "employee_process_skills", ["employee_id"])
    op.create_index("ix_employee_process_skills_process_id", "employee_process_skills", ["process_id"])

    op.create_table(
        "assignments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("employee_id", sa.Integer(), sa.ForeignKey("employees.id", ondelete="CASCADE"), nullable=False),
        sa.Column("brand_id", sa.Integer(), sa.ForeignKey("brands.id", ondelete="CASCADE"), nullable=False),
        sa.Column("process_id", sa.Integer(), sa.ForeignKey("processes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("shift", sa.String(24), nullable=False, server_default="GENERAL"),
        sa.Column("effective_start_date", sa.Date(), nullable=False),
        sa.Column("effective_end_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(24), nullable=False, server_default="ACTIVE"),
        sa.Column("responsibility_type", sa.String(24), nullable=False, server_default="PRIMARY"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint(
            "employee_id", "brand_id", "process_id", "shift", "effective_start_date",
            name="uq_assignment_unique_slot",
        ),
    )
    op.create_index("ix_assignments_id", "assignments", ["id"])
    op.create_index("ix_assignments_brand_process_status", "assignments", ["brand_id", "process_id", "status"])
    op.create_index("ix_assignments_employee_status", "assignments", ["employee_id", "status"])

    op.create_table(
        "operating_rules",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("brand_id", sa.Integer(), sa.ForeignKey("brands.id", ondelete="CASCADE"), nullable=False),
        sa.Column("process_id", sa.Integer(), sa.ForeignKey("processes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("calendar_type", sa.String(32), nullable=False, server_default="MON_SAT_NO_HOLIDAYS"),
        sa.Column("operating_weekdays", sa.JSON(), nullable=False),
        sa.Column("operate_on_holidays", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("min_staffing_default", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("weekday_min_staffing", sa.JSON(), nullable=True),
        sa.Column("default_shift", sa.String(24), nullable=False, server_default="GENERAL"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("brand_id", "process_id", name="uq_operating_rule_brand_process"),
    )
    op.create_index("ix_operating_rules_id", "operating_rules", ["id"])
    op.create_index("ix_operating_rules_brand_active", "operating_rules", ["brand_id", "is_active"])

    op.create_table(
        "weekly_off_rules",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("employee_id", sa.Integer(), sa.ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("preferred_day", sa.Integer(), nullable=False, server_default="6"),
        sa.Column("secondary_day", sa.Integer(), nullable=True),
        sa.Column("fixed_day_off", sa.Integer(), nullable=True),
        sa.Column("days_off_per_week", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("pattern", sa.String(24), nullable=False, server_default="COVERAGE_FIRST"),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_weekly_off_rules_id", "weekly_off_rules", ["id"])

    op.create_table(
        "employee_availability",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("employee_id", sa.Integer(), sa.ForeignKey("employees.id", ondelete="CASCADE"), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="UNAVAILABLE"),
        sa.Column("available_shifts", sa.JSON(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("updated_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("employee_id", "date", name="uq_employee_availability_date"),
    )
    op.create_index("ix_employee_availability_id", "employee_availability", ["id"])
    op.create_index("ix_employee_availability_date", "employee_availability", ["date"])
    op.create_index("ix_employee_availability_date_status", "employee_availability", ["date", "status"])

    op.create_table(
        "holidays",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("holiday_type", sa.String(24), nullable=False, server_default="NATIONAL"),
        sa.Column("is_global", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_holidays_id", "holidays", ["id"])
    op.create_index("ix_holidays_date", "holidays", ["date"])

    op.create_table(
        "holiday_brands",
        sa.Column("holiday_id", sa.Integer(), sa.ForeignKey("holidays.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("brand_id", sa.Integer(), sa.ForeignKey("brands.id", ondelete="CASCADE"), primary_key=True),
    )

    op.create_table(
        "leave_requests",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("employee_id", sa.Integer(), sa.ForeignKey("employees.id", ondelete="CASCADE"), nullable=False),
        sa.Column("leave_type", sa.String(24), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("status", sa.String(24), nullable=False, server_default="PENDING"),
        sa.Column("approved_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_leave_requests_id", "leave_requests", ["id"])
    op.create_index("ix_leave_requests_employee_dates", "leave_requests", ["employee_id", "start_date", "end_date"])
    op.create_index("ix_leave_requests_status_dates", "leave_requests", ["status", "start_date", "end_date"])

    op.create_table(
        "comp_offs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("employee_id", sa.Integer(), sa.ForeignKey("employees.id", ondelete="CASCADE"), nullable=False),
        sa.Column("earned_date", sa.Date(), nullable=False),
        sa.Column("used_date", sa.Date(), nullable=True),
        sa.Column("expiry_date", sa.Date(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("status", sa.String(24), nullable=False, server_default="AVAILABLE"),
        sa.Column("approved_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_comp_offs_id", "comp_offs", ["id"])
    op.create_index("ix_comp_offs_employee_status", "comp_offs", ["employee_id", "status"])

    op.create_table(
        "rosters",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("month", sa.Integer(), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(24), nullable=False, server_default="DRAFT"),
        sa.Column("generated_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("validated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("total_required_slots", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_covered_slots", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("coverage_percentage", sa.Float(), nullable=False, server_default="0"),
        sa.Column("mandatory_conflict_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("warning_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("month", "year", "version", name="uq_roster_month_year_version"),
    )
    op.create_index("ix_rosters_id", "rosters", ["id"])
    op.create_index("ix_rosters_year_month_status", "rosters", ["year", "month", "status"])

    op.create_table(
        "roster_entries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("roster_id", sa.Integer(), sa.ForeignKey("rosters.id", ondelete="CASCADE"), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("employee_id", sa.Integer(), sa.ForeignKey("employees.id", ondelete="CASCADE"), nullable=False),
        sa.Column("brand_id", sa.Integer(), sa.ForeignKey("brands.id", ondelete="SET NULL"), nullable=True),
        sa.Column("process_id", sa.Integer(), sa.ForeignKey("processes.id", ondelete="SET NULL"), nullable=True),
        sa.Column("shift", sa.String(24), nullable=False, server_default="GENERAL"),
        sa.Column("entry_status", sa.String(24), nullable=False, server_default="WORKING"),
        sa.Column("source", sa.String(24), nullable=False, server_default="GENERATED"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_roster_entries_id", "roster_entries", ["id"])
    op.create_index("ix_roster_entries_roster_date", "roster_entries", ["roster_id", "date"])
    op.create_index("ix_roster_entries_roster_emp_date", "roster_entries", ["roster_id", "employee_id", "date"])
    op.create_index(
        "ix_roster_entries_roster_brand_proc_date",
        "roster_entries",
        ["roster_id", "brand_id", "process_id", "date"],
    )

    op.create_table(
        "scheduling_conflicts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("roster_id", sa.Integer(), sa.ForeignKey("rosters.id", ondelete="CASCADE"), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("brand_id", sa.Integer(), sa.ForeignKey("brands.id", ondelete="SET NULL"), nullable=True),
        sa.Column("process_id", sa.Integer(), sa.ForeignKey("processes.id", ondelete="SET NULL"), nullable=True),
        sa.Column("employee_id", sa.Integer(), sa.ForeignKey("employees.id", ondelete="SET NULL"), nullable=True),
        sa.Column("conflict_type", sa.String(48), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False),
        sa.Column("is_mandatory", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("suggested_resolution", sa.Text(), nullable=True),
        sa.Column("resolution_status", sa.String(24), nullable=False, server_default="OPEN"),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.Column("resolved_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_scheduling_conflicts_id", "scheduling_conflicts", ["id"])
    op.create_index(
        "ix_conflicts_roster_status_severity",
        "scheduling_conflicts",
        ["roster_id", "resolution_status", "severity"],
    )
    op.create_index("ix_conflicts_roster_date", "scheduling_conflicts", ["roster_id", "date"])

    op.create_table(
        "roster_change_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("roster_id", sa.Integer(), sa.ForeignKey("rosters.id", ondelete="CASCADE"), nullable=False),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("entry_date", sa.Date(), nullable=True),
        sa.Column("employee_id", sa.Integer(), sa.ForeignKey("employees.id", ondelete="SET NULL"), nullable=True),
        sa.Column("previous_value", sa.JSON(), nullable=True),
        sa.Column("new_value", sa.JSON(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_roster_change_logs_id", "roster_change_logs", ["id"])
    op.create_index("ix_change_logs_roster_created", "roster_change_logs", ["roster_id", "created_at"])


def downgrade() -> None:
    op.drop_table("roster_change_logs")
    op.drop_table("scheduling_conflicts")
    op.drop_table("roster_entries")
    op.drop_table("rosters")
    op.drop_table("comp_offs")
    op.drop_table("leave_requests")
    op.drop_table("holiday_brands")
    op.drop_table("holidays")
    op.drop_table("employee_availability")
    op.drop_table("weekly_off_rules")
    op.drop_table("operating_rules")
    op.drop_table("assignments")
    op.drop_table("employee_process_skills")
    op.drop_table("processes")
    op.drop_table("brands")
    op.drop_table("users")
    with op.batch_alter_table("pods") as batch_op:
        batch_op.drop_constraint("fk_pods_pod_lead_id", type_="foreignkey")
    op.drop_table("employees")
    op.drop_table("pods")
