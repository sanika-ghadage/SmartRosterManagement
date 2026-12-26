from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import require_any_role, require_manager
from app.database import get_db
from app.models.user import User
from app.schemas.common import MessageResponse
from app.schemas.organization import PodCreate, PodResponse, PodUpdate
from app.services import organization_service

router = APIRouter(prefix="/pods", tags=["Pods"])


@router.get("", response_model=list[PodResponse])
def list_pods(
    include_inactive: bool = Query(default=True),
    db: Session = Depends(get_db),
    _: User = Depends(require_any_role),
):
    return organization_service.list_pods(db, include_inactive=include_inactive)


@router.post("", response_model=PodResponse, status_code=201)
def create_pod(
    payload: PodCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_manager),
):
    return organization_service.create_pod(db, payload)


@router.put("/{pod_id}", response_model=PodResponse)
def update_pod(
    pod_id: int,
    payload: PodUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_manager),
):
    return organization_service.update_pod(db, pod_id, payload)


@router.delete("/{pod_id}", response_model=MessageResponse)
def delete_pod(
    pod_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_manager),
):
    organization_service.delete_pod(db, pod_id)
    return MessageResponse(message="Pod removed or deactivated")
