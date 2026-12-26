from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import require_any_role, require_manager
from app.database import get_db
from app.models.user import User
from app.schemas.calendar import OperatingRuleCreate, OperatingRuleResponse, OperatingRuleUpdate
from app.schemas.common import MessageResponse
from app.services import calendar_service

router = APIRouter(prefix="/operating-rules", tags=["Operating Rules"])


@router.get("", response_model=list[OperatingRuleResponse])
def list_operating_rules(
    brand_id: Optional[int] = Query(default=None),
    process_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(require_any_role),
):
    return calendar_service.list_operating_rules(db, brand_id=brand_id, process_id=process_id)


@router.post("", response_model=OperatingRuleResponse, status_code=201)
def create_operating_rule(
    payload: OperatingRuleCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_manager),
):
    return calendar_service.create_operating_rule(db, payload)


@router.put("/{rule_id}", response_model=OperatingRuleResponse)
def update_operating_rule(
    rule_id: int,
    payload: OperatingRuleUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_manager),
):
    return calendar_service.update_operating_rule(db, rule_id, payload)


@router.delete("/{rule_id}", response_model=MessageResponse)
def delete_operating_rule(
    rule_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_manager),
):
    calendar_service.delete_operating_rule(db, rule_id)
    return MessageResponse(message="Operating rule deleted")
