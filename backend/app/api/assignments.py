from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import require_any_role, require_manager
from app.database import get_db
from app.models.organization import AssignmentStatus
from app.models.user import User
from app.schemas.common import MessageResponse
from app.schemas.organization import AssignmentCreate, AssignmentResponse, AssignmentUpdate
from app.services import organization_service

router = APIRouter(prefix="/assignments", tags=["Assignments"])


@router.get("", response_model=list[AssignmentResponse])
def list_assignments(
    employee_id: Optional[int] = Query(default=None),
    brand_id: Optional[int] = Query(default=None),
    process_id: Optional[int] = Query(default=None),
    status: Optional[AssignmentStatus] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_any_role),
):
    return organization_service.list_assignments(
        db=db,
        employee_id=employee_id,
        brand_id=brand_id,
        process_id=process_id,
        status=status,
    )


@router.post("", response_model=AssignmentResponse, status_code=201)
def create_assignment(
    payload: AssignmentCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_manager),
):
    return organization_service.create_assignment(db, payload)


@router.put("/{assignment_id}", response_model=AssignmentResponse)
def update_assignment(
    assignment_id: int,
    payload: AssignmentUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_manager),
):
    return organization_service.update_assignment(db, assignment_id, payload)


@router.delete("/{assignment_id}", response_model=MessageResponse)
def delete_assignment(
    assignment_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_manager),
):
    organization_service.delete_assignment(db, assignment_id)
    return MessageResponse(message="Assignment deleted")
