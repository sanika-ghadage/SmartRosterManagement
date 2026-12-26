from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import require_any_role
from app.core.exceptions import NotFoundError
from app.database import get_db
from app.models.roster import Roster
from app.models.user import User
from app.schemas.roster import CoverageSummaryResponse
from app.services.validation_engine import compute_roster_coverage

router = APIRouter(prefix="/coverage", tags=["Coverage"])


def _resolve_roster(db: Session, roster_id: Optional[int]) -> Roster:
    if roster_id is not None:
        roster = db.get(Roster, roster_id)
        if roster is None:
            raise NotFoundError("Roster not found")
        return roster
    roster = db.scalar(select(Roster).order_by(Roster.year.desc(), Roster.month.desc(), Roster.version.desc()))
    if roster is None:
        raise NotFoundError("No rosters found. Generate a roster first.")
    return roster


@router.get("/summary", response_model=CoverageSummaryResponse)
def get_coverage_summary(
    roster_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_any_role),
):
    roster = _resolve_roster(db, roster_id)
    return compute_roster_coverage(db, roster)


@router.get("/by-brand")
def get_coverage_by_brand(
    roster_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_any_role),
):
    roster = _resolve_roster(db, roster_id)
    return compute_roster_coverage(db, roster)["by_brand"]


@router.get("/by-process")
def get_coverage_by_process(
    roster_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_any_role),
):
    roster = _resolve_roster(db, roster_id)
    return compute_roster_coverage(db, roster)["by_process"]
