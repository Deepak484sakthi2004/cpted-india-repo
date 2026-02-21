"""
app/repositories/payment_repository.py
----------------------------------------
Payment and Purchase queries.
Idempotency enforced at DB level via unique constraint on gateway_payment_id.
"""
from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.all_models import Payment, Purchase
from app.repositories.base import BaseRepository


class PaymentRepository(BaseRepository[Payment]):
    def __init__(self, db: AsyncSession):
        super().__init__(Payment, db)

    async def get_by_gateway_order_id(self, order_id: str) -> Optional[Payment]:
        result = await self.db.execute(
            select(Payment).where(Payment.gateway_order_id == order_id)
        )
        return result.scalar_one_or_none()

    async def get_by_gateway_payment_id(self, payment_id: str) -> Optional[Payment]:
        """Used in webhook to detect duplicate processing."""
        result = await self.db.execute(
            select(Payment).where(Payment.gateway_payment_id == payment_id)
        )
        return result.scalar_one_or_none()

    async def create_pending_payment(
        self,
        user_email: str,
        course_id: UUID,
        gateway: str,
        gateway_order_id: str,
        amount: int,
        currency: str,
    ) -> Payment:
        return await self.create(
            user_email=user_email,
            course_id=course_id,
            gateway=gateway,
            gateway_order_id=gateway_order_id,
            amount=amount,
            currency=currency,
            status="pending",
        )

    async def mark_success(
        self,
        payment: Payment,
        gateway_payment_id: str,
        raw_webhook: str,
    ) -> Payment:
        payment.status = "success"
        payment.gateway_payment_id = gateway_payment_id
        payment.raw_webhook = raw_webhook
        await self.db.flush()
        return payment

    async def mark_failed(self, payment: Payment, raw_webhook: str) -> Payment:
        payment.status = "failed"
        payment.raw_webhook = raw_webhook
        await self.db.flush()
        return payment


class PurchaseRepository(BaseRepository[Purchase]):
    def __init__(self, db: AsyncSession):
        super().__init__(Purchase, db)

    async def exists(self, user_id: UUID, course_id: UUID) -> bool:
        result = await self.db.execute(
            select(Purchase.id).where(
                Purchase.user_id == user_id,
                Purchase.course_id == course_id,
            )
        )
        return result.scalar_one_or_none() is not None

    async def get_by_user(self, user_id: UUID) -> list[Purchase]:
        from sqlalchemy.orm import selectinload
        from app.models.all_models import Course
        result = await self.db.execute(
            select(Purchase)
            .where(Purchase.user_id == user_id)
            .options(selectinload(Purchase.course))
            .order_by(Purchase.purchased_at.desc())
        )
        return list(result.scalars().all())

    async def create_purchase(
        self,
        user_id: UUID,
        course_id: UUID,
        amount_paid: float,
        currency: str,
    ) -> Purchase:
        return await self.create(
            user_id=user_id,
            course_id=course_id,
            amount_paid=amount_paid,
            currency=currency,
        )