from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import require_any_role, require_manager
from app.database import get_db
from app.models.user import User
from app.schemas.common import MessageResponse
from app.schemas.organization import ProcessCreate, ProcessResponse, ProcessUpdate
from app.services import organization_service

router = APIRouter(prefix="/processes", tags=["Processes"])


@router.get("", response_model=list[ProcessResponse])
def list_processes(
    include_inactive: bool = Query(default=True),
    db: Session = Depends(get_db),
    _: User = Depends(require_any_role),
):
    return organization_service.list_processes(db, include_inactive=include_inactive)


@router.post("", response_model=ProcessResponse, status_code=201)
def create_process(
    payload: ProcessCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_manager),
):
    return organization_service.create_process(db, payload)


@router.put("/{process_id}", response_model=ProcessResponse)
def update_process(
    process_id: int,
    payload: ProcessUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_manager),
):
    return organization_service.update_process(db, process_id, payload)


@router.delete("/{process_id}", response_model=MessageResponse)
def delete_process(
    process_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_manager),
):
    organization_service.delete_process(db, process_id)
    return MessageResponse(message="Process removed or deactivated")
