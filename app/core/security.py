import hashlib
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

import bcrypt
from jose import JWTError, jwt

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


def _prepare_password(plain: str) -> bytes:
    # SHA-256 first so any length password works (bcrypt limit is 72 bytes)
    return hashlib.sha256(plain.encode()).hexdigest().encode()


def hash_password(plain: str) -> str:
    hashed = bcrypt.hashpw(_prepare_password(plain), bcrypt.gensalt(rounds=settings.BCRYPT_ROUNDS))
    print(f"Password prepared for hashing: {_prepare_password(plain)}")  # Debug log
    print(f"Password hashed: {hashed.decode()}")  # Debug log
    return hashed.decode()


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(_prepare_password(plain), hashed.encode())


TOKEN_TYPE_ACCESS = "access"
TOKEN_TYPE_REFRESH = "refresh"


def _create_token(subject, token_type, role, secret, expire_delta):
    now = datetime.now(timezone.utc)
    payload = {"sub": subject, "type": token_type, "role": role, "iat": now, "exp": now + expire_delta}
    return jwt.encode(payload, secret, algorithm=settings.JWT_ALGORITHM)


def create_access_token(user_id: UUID, role: str = "student") -> str:
    return _create_token(str(user_id), TOKEN_TYPE_ACCESS, role, settings.JWT_ACCESS_SECRET,
                         timedelta(minutes=settings.JWT_ACCESS_EXPIRE_MINUTES))


def create_refresh_token(user_id: UUID, role: str = "student") -> str:
    return _create_token(str(user_id), TOKEN_TYPE_REFRESH, role, settings.JWT_REFRESH_SECRET,
                         timedelta(days=settings.JWT_REFRESH_EXPIRE_DAYS))


def decode_access_token(token: str) -> Optional[dict]:
    try:
        payload = jwt.decode(token, settings.JWT_ACCESS_SECRET, algorithms=[settings.JWT_ALGORITHM])
        if payload.get("type") != TOKEN_TYPE_ACCESS:
            return None
        return payload
    except JWTError:
        return None


def decode_refresh_token(token: str) -> Optional[dict]:
    try:
        payload = jwt.decode(token, settings.JWT_REFRESH_SECRET, algorithms=[settings.JWT_ALGORITHM])
        if payload.get("type") != TOKEN_TYPE_REFRESH:
            return None
        return payload
    except JWTError:
        return None
