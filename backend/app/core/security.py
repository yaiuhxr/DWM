"""Argon2 password hashing, JWT token lifecycle, and RBAC dependencies."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, Optional

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError
from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.db.session import get_db

_hasher = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=2)


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, plain_password)
    except (VerifyMismatchError, InvalidHashError, Exception):
        return False


def _create_token(
    subject: str,
    token_type: str,
    role: str,
    token_version: int,
    expires_delta: timedelta,
) -> tuple[str, str, datetime]:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expire = now + expires_delta
    jti = uuid.uuid4().hex
    payload: Dict[str, Any] = {
        "sub": subject,
        "type": token_type,
        "role": role,
        "tv": token_version,
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    token = jwt.encode(payload, settings.resolve_secret_key(), algorithm=settings.jwt_algorithm)
    return token, jti, expire


def create_access_token(user_id: str, role: str, token_version: int) -> str:
    settings = get_settings()
    token, _, _ = _create_token(
        subject=user_id,
        token_type="access",
        role=role,
        token_version=token_version,
        expires_delta=timedelta(minutes=settings.access_token_expire_minutes),
    )
    return token


def create_refresh_token(user_id: str, role: str, token_version: int) -> str:
    settings = get_settings()
    token, _, _ = _create_token(
        subject=user_id,
        token_type="refresh",
        role=role,
        token_version=token_version,
        expires_delta=timedelta(days=settings.refresh_token_expire_days),
    )
    return token


def decode_token(token: str, expected_type: str = "access") -> Dict[str, Any]:
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.resolve_secret_key(),
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "exp", "type", "jti"]},
        )
    except jwt.ExpiredSignatureError:
        raise UnauthorizedError("Your session has expired. Please sign in again.", code="TOKEN_EXPIRED")
    except jwt.InvalidTokenError:
        raise UnauthorizedError("Invalid authentication credentials.", code="INVALID_TOKEN")

    if payload.get("type") != expected_type:
        raise UnauthorizedError("Invalid token type.", code="INVALID_TOKEN_TYPE")
    return payload


def get_current_user(
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
):
    from app.db.models import RevokedToken, User

    if not authorization or not authorization.lower().startswith("bearer "):
        raise UnauthorizedError("Authentication required.")
    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise UnauthorizedError("Authentication token missing.")

    payload = decode_token(token, expected_type="access")
    jti = payload.get("jti")
    if jti and db.query(RevokedToken.id).filter(RevokedToken.jti == jti).first():
        raise UnauthorizedError("Session has been revoked. Please sign in again.", code="TOKEN_REVOKED")

    user = db.query(User).filter(User.id == payload["sub"], User.is_active.is_(True)).first()
    if not user:
        raise UnauthorizedError("Account not found or inactive.")
    if int(payload.get("tv", 0)) != user.token_version:
        raise UnauthorizedError("Session invalidated. Please sign in again.", code="TOKEN_INVALIDATED")
    return user


def require_roles(*allowed_roles: str) -> Callable:
    def _checker(current_user=Depends(get_current_user)):
        if current_user.role not in allowed_roles:
            raise ForbiddenError("You do not have permission to perform this action.")
        return current_user

    return _checker
