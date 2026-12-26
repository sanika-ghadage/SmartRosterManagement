from typing import Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.deps import require_any_role
from app.database import get_db
from app.models.user import User
from app.services import report_service

router = APIRouter(prefix="/reports", tags=["Reports & Exports"])

ALLOWED_REPORT_TYPES = {
    "attendance",
    "brand_coverage",
    "process_staffing",
    "pod_workload",
    "weekly_off_distribution",
    "leave_summary",
    "conflicts",
    "monthly_roster",
}


@router.get("/{report_type}")
def preview_report(
    report_type: str,
    roster_id: Optional[int] = Query(default=None),
    pod_id: Optional[int] = Query(default=None),
    brand_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_any_role),
):
    if report_type not in ALLOWED_REPORT_TYPES:
        report_type = "monthly_roster"
    title, headers, rows = report_service.build_report(db, report_type, roster_id=roster_id, pod_id=pod_id, brand_id=brand_id)
    return {
        "report_type": report_type,
        "title": title,
        "headers": headers,
        "rows": rows[:500],
        "total_rows": len(rows),
    }


@router.get("/{report_type}/export")
def export_report(
    report_type: str,
    format: str = Query(default="csv", pattern="^(csv|xlsx)$"),
    roster_id: Optional[int] = Query(default=None),
    pod_id: Optional[int] = Query(default=None),
    brand_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_any_role),
):
    if report_type not in ALLOWED_REPORT_TYPES:
        report_type = "monthly_roster"
    title, headers, rows = report_service.build_report(db, report_type, roster_id=roster_id, pod_id=pod_id, brand_id=brand_id)
    filename_base = f"smart_roster_{report_type}"
    if format == "xlsx":
        content = report_service.export_to_excel(title, headers, rows)
        return Response(
            content=content,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{filename_base}.xlsx"'},
        )
    content = report_service.export_to_csv(headers, rows)
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename_base}.csv"'},
    )
