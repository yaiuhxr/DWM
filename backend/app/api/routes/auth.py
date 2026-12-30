"""Authentication & user profile routes (Argon2 + JWT access/refresh + revocation)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Header, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.db.models import AuditLog, RevokedToken, User
from app.db.session import get_db
from app.schemas import (
    ChangePasswordRequest,
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserResponse,
)
from app.services.bootstrap import seed_demo_dataset_for_user

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if db.query(User.id).filter(User.email == email).first():
        raise ConflictError("An account with this email already exists.")

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role="analyst",
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    if payload.include_demo_dataset:
        try:
            seed_demo_dataset_for_user(db, user, set_active=True)
            db.refresh(user)
        except Exception:
            # User registration still succeeds cleanly even if demo seeding encounters an issue
            db.rollback()
            db.refresh(user)

    db.add(AuditLog(owner_id=user.id, action="user.register", entity_type="user", entity_id=user.id))
    db.commit()

    settings = get_settings()
    return TokenResponse(
        access_token=create_access_token(user.id, user.role, user.token_version),
        refresh_token=create_refresh_token(user.id, user.role, user.token_version),
        expires_in_minutes=settings.access_token_expire_minutes,
        user=UserResponse.model_validate(user),
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email, User.is_active.is_(True)).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise UnauthorizedError("Invalid email or password.")

    db.add(AuditLog(owner_id=user.id, action="user.login", entity_type="user", entity_id=user.id))
    db.commit()

    settings = get_settings()
    return TokenResponse(
        access_token=create_access_token(user.id, user.role, user.token_version),
        refresh_token=create_refresh_token(user.id, user.role, user.token_version),
        expires_in_minutes=settings.access_token_expire_minutes,
        user=UserResponse.model_validate(user),
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(payload: RefreshRequest, db: Session = Depends(get_db)):
    claims = decode_token(payload.refresh_token, expected_type="refresh")
    jti = claims.get("jti")
    if jti and db.query(RevokedToken.id).filter(RevokedToken.jti == jti).first():
        raise UnauthorizedError("Refresh token has been revoked.")

    user = db.query(User).filter(User.id == claims["sub"], User.is_active.is_(True)).first()
    if not user or int(claims.get("tv", 0)) != user.token_version:
        raise UnauthorizedError("Session is no longer valid.")

    settings = get_settings()
    return TokenResponse(
        access_token=create_access_token(user.id, user.role, user.token_version),
        refresh_token=create_refresh_token(user.id, user.role, user.token_version),
        expires_in_minutes=settings.access_token_expire_minutes,
        user=UserResponse.model_validate(user),
    )


@router.post("/logout")
def logout(
    authorization: Optional[str] = Header(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
        try:
            claims = decode_token(token, expected_type="access")
            jti = claims.get("jti")
            exp_ts = claims.get("exp")
            if jti and not db.query(RevokedToken.id).filter(RevokedToken.jti == jti).first():
                db.add(
                    RevokedToken(
                        jti=jti,
                        user_id=current_user.id,
                        expires_at=datetime.fromtimestamp(exp_ts, tz=timezone.utc),
                    )
                )
                db.commit()
        except Exception:
            pass
    return {"success": True, "message": "Signed out successfully."}


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return UserResponse.model_validate(current_user)


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise UnauthorizedError("Current password is incorrect.")
    current_user.password_hash = hash_password(payload.new_password)
    current_user.token_version = (current_user.token_version or 1) + 1
    db.add(AuditLog(owner_id=current_user.id, action="user.password_change", entity_type="user", entity_id=current_user.id))
    db.commit()
    settings = get_settings()
    return TokenResponse(
        access_token=create_access_token(current_user.id, current_user.role, current_user.token_version),
        refresh_token=create_refresh_token(current_user.id, current_user.role, current_user.token_version),
        expires_in_minutes=settings.access_token_expire_minutes,
        user=UserResponse.model_validate(current_user),
    )
