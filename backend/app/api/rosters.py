from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.deps import require_any_role, require_manager
from app.database import get_db
from app.models.roster import RosterEntryStatus, RosterStatus
from app.models.user import User, UserRole
from app.schemas.roster import (
    BackupRecommendation,
    ManualEditImpactResponse,
    RegenerateAffectedRequest,
    RegenerateAffectedResponse,
    RosterDetailResponse,
    RosterEntryCreateRequest,
    RosterEntryUpdateRequest,
    RosterGenerateRequest,
    RosterSummaryResponse,
    RosterUpdateRequest,
)
from app.services import roster_engine, roster_service, validation_engine

router = APIRouter(prefix="/rosters", tags=["Rosters"])


@router.get("", response_model=list[RosterSummaryResponse])
def list_rosters(
    year: Optional[int] = Query(default=None),
    month: Optional[int] = Query(default=None),
    status: Optional[RosterStatus] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_any_role),
):
    return roster_service.list_rosters(db, year=year, month=month, status=status)


@router.post("/generate", response_model=RosterSummaryResponse, status_code=201)
def generate_roster(
    payload: RosterGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_manager),
):
    roster = roster_engine.generate_monthly_roster(
        db=db,
        year=payload.year,
        month=payload.month,
        name=payload.name,
        notes=payload.notes,
        generated_by_id=current_user.id,
        respect_max_weekly_days=payload.respect_max_weekly_days,
    )
    return RosterSummaryResponse.model_validate(roster)


@router.get("/{roster_id}", response_model=RosterDetailResponse)
def get_roster(
    roster_id: int,
    pod_id: Optional[int] = Query(default=None),
    brand_id: Optional[int] = Query(default=None),
    process_id: Optional[int] = Query(default=None),
    employee_id: Optional[int] = Query(default=None),
    entry_status: Optional[RosterEntryStatus] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_any_role),
):
    # Strictly scope Pod Leads to their own assigned pod
    effective_pod_id = pod_id
    if current_user.role == UserRole.POD_LEAD and current_user.employee and current_user.employee.pod_id:
        if pod_id is not None and pod_id != current_user.employee.pod_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Pod Leads may only view schedules for their assigned pod",
            )
        effective_pod_id = current_user.employee.pod_id
    return roster_service.get_roster_detail(
        db=db,
        roster_id=roster_id,
        pod_id=effective_pod_id,
        brand_id=brand_id,
        process_id=process_id,
        employee_id=employee_id,
        entry_status=entry_status,
    )


@router.put("/{roster_id}", response_model=RosterSummaryResponse)
def update_roster(
    roster_id: int,
    payload: RosterUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_manager),
):
    return roster_service.update_roster_meta(db, roster_id, payload, current_user.id)


@router.post("/{roster_id}/validate")
def validate_roster(
    roster_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_manager),
):
    return roster_service.validate_roster_action(db, roster_id, current_user.id)


@router.post("/{roster_id}/publish", response_model=RosterSummaryResponse)
def publish_roster(
    roster_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_manager),
):
    return roster_service.publish_roster(db, roster_id, current_user.id)


@router.post("/{roster_id}/regenerate-affected", response_model=RegenerateAffectedResponse)
def regenerate_affected(
    roster_id: int,
    payload: RegenerateAffectedRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_manager),
):
    return roster_engine.regenerate_affected_dates(
        db=db,
        roster_id=roster_id,
        dates=payload.dates,
        employee_id=payload.employee_id,
        brand_ids=payload.brand_ids,
        apply_changes=payload.apply_changes,
        auto_assign_backup=payload.auto_assign_backup,
        actor_id=current_user.id,
        reason=payload.reason,
    )


@router.get("/{roster_id}/backup-recommendations", response_model=list[BackupRecommendation])
def get_backup_recommendations(
    roster_id: int,
    target_date: date = Query(...),
    brand_id: int = Query(...),
    process_id: int = Query(...),
    shift: str = Query(default="GENERAL"),
    db: Session = Depends(get_db),
    _: User = Depends(require_any_role),
):
    return validation_engine.recommend_backups(
        db=db,
        roster_id=roster_id,
        target_date=target_date,
        brand_id=brand_id,
        process_id=process_id,
        required_shift=shift,
    )


@router.post("/{roster_id}/entries", response_model=ManualEditImpactResponse, status_code=201)
def add_roster_entry(
    roster_id: int,
    payload: RosterEntryCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_manager),
):
    return roster_service.add_manual_entry(db, roster_id, payload, current_user.id)


@router.put("/{roster_id}/entries/{entry_id}", response_model=ManualEditImpactResponse)
def edit_roster_entry(
    roster_id: int,
    entry_id: int,
    payload: RosterEntryUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_manager),
):
    return roster_service.update_manual_entry(db, roster_id, entry_id, payload, current_user.id)


@router.delete("/{roster_id}/entries/{entry_id}")
def delete_roster_entry(
    roster_id: int,
    entry_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_manager),
):
    return roster_service.delete_manual_entry(db, roster_id, entry_id, current_user.id)
