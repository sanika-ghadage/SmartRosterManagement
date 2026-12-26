from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.core.exceptions import ConflictError, DomainError, NotFoundError
from app.core.security import create_access_token, hash_password, verify_password
from app.models.organization import Employee
from app.models.user import User
from app.schemas.auth import TokenResponse, UserCreate, UserResponse, UserUpdate


def serialize_user(user: User) -> UserResponse:
    pod_id = user.employee.pod_id if user.employee else None
    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        employee_id=user.employee_id,
        pod_id=pod_id,
        is_active=user.is_active,
        created_at=user.created_at,
    )


def authenticate_user(db: Session, email: str, password: str) -> TokenResponse:
    user = db.scalar(
        select(User).options(joinedload(User.employee)).where(User.email == email.lower().strip())
    )
    if user is None or not verify_password(password, user.password_hash):
        raise DomainError("Invalid email or password", status_code=401, code="INVALID_CREDENTIALS")
    if not user.is_active:
        raise DomainError("Your account has been deactivated", status_code=403, code="ACCOUNT_INACTIVE")

    token = create_access_token(
        subject=user.id,
        role=user.role.value,
        extra_claims={"email": user.email, "name": user.full_name},
    )
    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.access_token_expire_minutes,
        user=serialize_user(user),
    )


def list_users(db: Session) -> list[UserResponse]:
    users = list(db.scalars(select(User).options(joinedload(User.employee)).order_by(User.id)))
    return [serialize_user(u) for u in users]


def create_user(db: Session, payload: UserCreate) -> UserResponse:
    email = payload.email.lower().strip()
    if db.scalar(select(User).where(User.email == email)):
        raise ConflictError(f"User with email '{email}' already exists")
    if payload.employee_id is not None and not db.get(Employee, payload.employee_id):
        raise NotFoundError(f"Employee {payload.employee_id} not found")

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role=payload.role,
        employee_id=payload.employee_id,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    user = db.scalar(select(User).options(joinedload(User.employee)).where(User.id == user.id))
    return serialize_user(user)


def update_user(db: Session, user_id: int, payload: UserUpdate) -> UserResponse:
    user = db.scalar(select(User).options(joinedload(User.employee)).where(User.id == user_id))
    if user is None:
        raise NotFoundError("User not found")
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(user, k, v)
    db.commit()
    user = db.scalar(select(User).options(joinedload(User.employee)).where(User.id == user_id))
    return serialize_user(user)


def change_password(db: Session, user: User, current_password: str, new_password: str) -> None:
    if not verify_password(current_password, user.password_hash):
        raise DomainError("Current password is incorrect", status_code=400, code="INVALID_PASSWORD")
    user.password_hash = hash_password(new_password)
    db.commit()
