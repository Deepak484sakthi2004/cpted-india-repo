"""
app/repositories/user_repository.py
------------------------------------
User-specific database queries.
"""
from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.all_models import User
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    def __init__(self, db: AsyncSession):
        super().__init__(User, db)

    async def get_by_email(self, email: str) -> Optional[User]:
        result = await self.db.execute(
            select(User).where(User.email == email.lower())
        )
        return result.scalar_one_or_none()

    async def get_active_by_email(self, email: str) -> Optional[User]:
        result = await self.db.execute(
            select(User).where(
                User.email == email.lower(),
                User.is_active == True,
            )
        )
        return result.scalar_one_or_none()

    async def exists_by_email(self, email: str) -> bool:
        result = await self.db.execute(
            select(User.id).where(User.email == email.lower())
        )
        return result.scalar_one_or_none() is not None

    async def create_user(
        self,
        email: str,
        full_name: str,
        hashed_password: Optional[str] = None,
        signup_allowed: bool = False,
        role: str = "student",
    ) -> User:
        return await self.create(
            email=email.lower(),
            full_name=full_name,
            hashed_password=hashed_password,
            signup_allowed=signup_allowed,
            role=role,
        )