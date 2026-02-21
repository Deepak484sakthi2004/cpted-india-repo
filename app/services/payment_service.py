"""
app/services/payment_service.py
---------------------------------
Payment orchestration:
1. Initiate: create gateway order → store pending Payment
2. Webhook: verify signature → idempotency check → create Purchase + User
"""
import json
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    NotFoundError,
    PaymentAlreadyProcessedError,
    PaymentVerificationError,
)
from app.core.logging import get_logger
from app.models.all_models import Payment
from app.repositories.course_repository import CourseRepository
from app.repositories.payment_repository import PaymentRepository, PurchaseRepository
from app.repositories.progress_repository import ProgressRepository
from app.repositories.user_repository import UserRepository
from app.schemas.schemas import CreatePaymentRequest, CreatePaymentResponse
from app.services.payment.base import get_payment_gateway

logger = get_logger(__name__)


class PaymentService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.payment_repo = PaymentRepository(db)
        self.purchase_repo = PurchaseRepository(db)
        self.user_repo = UserRepository(db)
        self.course_repo = CourseRepository(db)
        self.progress_repo = ProgressRepository(db)
        self.gateway = get_payment_gateway()

    async def initiate_payment(
        self, payload: CreatePaymentRequest
    ) -> CreatePaymentResponse:
        """
        Step 1: Create a gateway order.
        Stores a pending Payment record with the gateway order ID.
        Returns gateway credentials to the frontend.
        """
        course = await self.course_repo.get_by_id(payload.course_id)
        if not course or not course.is_published:
            raise NotFoundError("Course", payload.course_id)

        # Convert price to smallest unit (multiply by 100)
        amount_in_paise = int(float(course.price) * 100)

        # Create gateway order
        order = await self.gateway.create_order(
            amount_in_paise=amount_in_paise,
            currency=course.currency,
            receipt=str(payload.course_id),
            notes={"email": payload.user_email, "course": course.slug},
        )

        # Persist pending payment
        payment = await self.payment_repo.create_pending_payment(
            user_email=payload.user_email.lower(),
            course_id=course.id,
            gateway=type(self.gateway).__name__.lower().replace("adapter", ""),
            gateway_order_id=order.order_id,
            amount=order.amount,
            currency=order.currency,
        )

        logger.info(
            "payment_initiated",
            payment_id=str(payment.id),
            gateway_order_id=order.order_id,
            email=payload.user_email,
        )

        return CreatePaymentResponse(
            internal_payment_id=payment.id,
            gateway_order_id=order.order_id,
            amount=order.amount,
            currency=order.currency,
            gateway_key=order.gateway_public_key,
            course_title=course.title,
        )

    async def handle_webhook(self, raw_body: bytes, headers: dict) -> dict:
        """
        Step 2: Process payment confirmation webhook.

        Idempotency guarantee:
        - gateway_payment_id has a UNIQUE constraint in DB
        - If already processed, raises PaymentAlreadyProcessedError

        On success:
        - Creates stub User (signup_allowed=True) if not exists
        - Creates Purchase record
        - Initialises UserCourseProgress
        """
        result = self.gateway.verify_webhook(raw_body, headers)

        if not result.is_valid_signature:
            logger.warning(
                "webhook_signature_invalid",
                order_id=result.gateway_order_id,
            )
            raise PaymentVerificationError()

        if result.status != "success":
            logger.info(
                "webhook_payment_failed",
                order_id=result.gateway_order_id,
                payment_id=result.gateway_payment_id,
            )
            payment = await self.payment_repo.get_by_gateway_order_id(
                result.gateway_order_id
            )
            if payment:
                await self.payment_repo.mark_failed(
                    payment, json.dumps(result.raw)
                )
            return {"status": "failed"}

        # Idempotency: check if this payment was already processed
        existing = await self.payment_repo.get_by_gateway_payment_id(
            result.gateway_payment_id
        )
        if existing and existing.status == "success":
            logger.info(
                "webhook_duplicate_ignored",
                payment_id=result.gateway_payment_id,
            )
            return {"status": "already_processed"}

        # Fetch the pending payment we created in step 1
        payment = await self.payment_repo.get_by_gateway_order_id(
            result.gateway_order_id
        )
        if not payment:
            logger.error(
                "webhook_payment_not_found",
                order_id=result.gateway_order_id,
            )
            return {"status": "not_found"}

        # Mark payment success
        await self.payment_repo.mark_success(
            payment,
            gateway_payment_id=result.gateway_payment_id,
            raw_webhook=json.dumps(result.raw),
        )

        # Create or fetch user
        user = await self.user_repo.get_by_email(payment.user_email)
        if not user:
            user = await self.user_repo.create_user(
                email=payment.user_email,
                full_name="",  # Will be set during signup
                signup_allowed=True,
            )
            logger.info(
                "user_stub_created",
                email=payment.user_email,
                user_id=str(user.id),
            )
        else:
            # Allow re-purchase scenario — enable signup again
            user.signup_allowed = True
            await self.db.flush()

        # Create purchase record (idempotent: unique constraint handles duplicates)
        already_purchased = await self.purchase_repo.exists(user.id, payment.course_id)
        if not already_purchased:
            await self.purchase_repo.create_purchase(
                user_id=user.id,
                course_id=payment.course_id,
                amount_paid=float(payment.amount) / 100,
                currency=payment.currency,
            )

            # Initialise course progress
            total_lessons = await self.course_repo.count_total_lessons(
                payment.course_id
            )
            await self.progress_repo.init_course_progress(
                user_id=user.id,
                course_id=payment.course_id,
                total_lessons=total_lessons,
            )

        logger.info(
            "payment_webhook_processed",
            payment_id=result.gateway_payment_id,
            user_id=str(user.id),
            course_id=str(payment.course_id),
        )

        return {"status": "success"}