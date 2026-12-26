from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import require_any_role, require_manager
from app.database import get_db
from app.models.user import User
from app.schemas.common import MessageResponse
from app.schemas.organization import BrandCreate, BrandResponse, BrandUpdate
from app.services import organization_service

router = APIRouter(prefix="/brands", tags=["Brands"])


@router.get("", response_model=list[BrandResponse])
def list_brands(
    include_inactive: bool = Query(default=True),
    db: Session = Depends(get_db),
    _: User = Depends(require_any_role),
):
    return organization_service.list_brands(db, include_inactive=include_inactive)


@router.post("", response_model=BrandResponse, status_code=201)
def create_brand(
    payload: BrandCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_manager),
):
    return organization_service.create_brand(db, payload)


@router.put("/{brand_id}", response_model=BrandResponse)
def update_brand(
    brand_id: int,
    payload: BrandUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_manager),
):
    return organization_service.update_brand(db, brand_id, payload)


@router.delete("/{brand_id}", response_model=MessageResponse)
def delete_brand(
    brand_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_manager),
):
    organization_service.delete_brand(db, brand_id)
    return MessageResponse(message="Brand removed or deactivated")
