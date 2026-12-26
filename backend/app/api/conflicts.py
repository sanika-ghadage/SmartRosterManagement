from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import require_any_role, require_manager
from app.database import get_db
from app.models.roster import ConflictResolutionStatus, ConflictSeverity
from app.models.user import User
from app.schemas.roster import ConflictResolveRequest, ConflictResponse
from app.services import roster_service

router = APIRouter(prefix="/conflicts", tags=["Conflicts"])


@router.get("", response_model=list[ConflictResponse])
def list_conflicts(
    roster_id: Optional[int] = Query(default=None),
    severity: Optional[ConflictSeverity] = Query(default=None),
    resolution_status: Optional[ConflictResolutionStatus] = Query(default=None),
    brand_id: Optional[int] = Query(default=None),
    is_mandatory: Optional[bool] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_any_role),
):
    return roster_service.list_conflicts(
        db=db,
        roster_id=roster_id,
        severity=severity,
        resolution_status=resolution_status,
        brand_id=brand_id,
        is_mandatory=is_mandatory,
    )


@router.get("/{conflict_id}", response_model=ConflictResponse)
def get_conflict(
    conflict_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_any_role),
):
    return roster_service.get_conflict(db, conflict_id)


@router.put("/{conflict_id}/resolve", response_model=ConflictResponse)
def resolve_conflict(
    conflict_id: int,
    payload: ConflictResolveRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_manager),
):
    return roster_service.resolve_conflict(db, conflict_id, payload, current_user.id)
