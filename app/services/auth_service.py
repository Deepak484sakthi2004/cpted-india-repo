"""
app/services/auth_service.py
------------------------------
Authentication business logic.
Signup is only allowed AFTER a purchase has been confirmed.
"""
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    InvalidCredentialsError,
    NoPurchaseError,
    TokenInvalidError,
    UserAlreadyExistsError,
)
from app.core.logging import get_logger
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    hash_password,
    verify_password,
)
from app.models.all_models import User
from app.repositories.user_repository import UserRepository
from app.schemas.schemas import LoginRequest, SignupRequest, TokenResponse

logger = get_logger(__name__)


class AuthService:
    def __init__(self, db: AsyncSession):
        self.user_repo = UserRepository(db)

    def _make_token_response(self, user: User) -> TokenResponse:
        from app.core.config import settings
        access = create_access_token(user.id, role=user.role)
        refresh = create_refresh_token(user.id, role=user.role)
        return TokenResponse(
            access_token=access,
            refresh_token=refresh,
            expires_in=settings.JWT_ACCESS_EXPIRE_MINUTES * 60,
        )

    async def signup(self, payload: SignupRequest) -> TokenResponse:
        """
        Create user account.
        Only succeeds if signup_allowed=True (set by payment webhook).
        """
        existing = await self.user_repo.get_by_email(payload.email)

        if existing and existing.hashed_password:
            raise UserAlreadyExistsError(payload.email)

        if existing and not existing.signup_allowed:
            raise NoPurchaseError()

        if not existing:
            # Check if a stub user was created by the payment webhook
            raise NoPurchaseError()

        # Stub user exists (created by payment webhook) — complete registration
        existing.full_name = payload.full_name
        existing.hashed_password = hash_password(payload.password)
        existing.signup_allowed = False  # Consumed
        await self.user_repo.db.flush()

        logger.info("user_signup_complete", user_id=str(existing.id))
        return self._make_token_response(existing)

    async def login(self, payload: LoginRequest) -> TokenResponse:
        """
        Login with email + password.
        Requires: user exists, is_active, has a password (completed signup).
        """
        user = await self.user_repo.get_active_by_email(payload.email)

        if not user or not user.hashed_password:
            raise InvalidCredentialsError()

        if not verify_password(payload.password, user.hashed_password):
            logger.warning("login_failed_bad_password", email=payload.email)
            raise InvalidCredentialsError()

        logger.info("user_login", user_id=str(user.id))
        return self._make_token_response(user)

    async def refresh(self, refresh_token: str) -> TokenResponse:
        """Issue new access + refresh token pair from a valid refresh token."""
        payload = decode_refresh_token(refresh_token)
        if not payload:
            raise TokenInvalidError()

        user_id = UUID(payload["sub"])
        user = await self.user_repo.get_by_id(user_id)

        if not user or not user.is_active:
            raise TokenInvalidError()

        logger.info("token_refreshed", user_id=str(user_id))
        return self._make_token_response(user)