"""
app/api/v1/endpoints/payments.py
----------------------------------
Payment initiation and webhook endpoints.

Webhook security:
- Raw body is read BEFORE FastAPI parses JSON (signature is over raw bytes)
- Signature verified inside PaymentService via the gateway adapter
- 200 returned immediately if signature is invalid to avoid retry floods
"""
from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.session import get_db
from app.schemas.schemas import CreatePaymentRequest, CreatePaymentResponse
from app.services.payment_service import PaymentService

logger = get_logger(__name__)
router = APIRouter(prefix="/payments", tags=["Payments"])


@router.post("/initiate", response_model=CreatePaymentResponse, status_code=201)
async def initiate_payment(
    payload: CreatePaymentRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Create a payment order with the configured gateway.
    
    Flow:
    1. Validate course exists and is published
    2. Create order with payment gateway
    3. Store pending Payment record
    4. Return gateway credentials to frontend
    
    The frontend uses these credentials to open the payment modal/SDK.
    """
    service = PaymentService(db)
    return await service.initiate_payment(payload)


@router.post("/webhook", status_code=200)
async def payment_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    Payment gateway webhook handler.
    
    CRITICAL: Raw body must be read here — after .body() is consumed,
    it cannot be re-read. Signature is computed over raw bytes.
    
    Idempotency:
    - Processing the same webhook twice is safe
    - DB unique constraint on gateway_payment_id prevents duplicate purchases
    
    Always returns 200 to prevent gateway retry storms.
    """
    raw_body = await request.body()
    headers = dict(request.headers)

    try:
        service = PaymentService(db)
        result = await service.handle_webhook(raw_body, headers)
        return {"received": True, "result": result["status"]}
    except Exception as exc:
        # Log but return 200 — we don't want gateway to retry
        logger.error("webhook_processing_error", error=str(exc), exc_info=True)
        return {"received": True, "result": "error"}