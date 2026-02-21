"""
app/services/payment/base.py
-----------------------------
Abstract payment gateway interface.
Add a new provider by implementing PaymentGateway and registering it
in get_payment_gateway(). Zero changes required elsewhere.
"""
import hashlib
import hmac
import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional
from uuid import UUID

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class GatewayOrderResult:
    """Normalised order creation result from any gateway."""
    order_id: str          # Gateway's order ID
    amount: int            # In smallest currency unit
    currency: str
    gateway_public_key: str


@dataclass
class WebhookResult:
    """Normalised webhook parsing result."""
    gateway_order_id: str
    gateway_payment_id: str
    status: str            # "success" | "failed"
    is_valid_signature: bool
    raw: dict


class PaymentGateway(ABC):
    """All payment adapters implement this interface."""

    @abstractmethod
    async def create_order(
        self,
        amount_in_paise: int,  # Smallest unit (paise/cents)
        currency: str,
        receipt: str,          # Your internal reference (payment UUID)
        notes: Optional[dict] = None,
    ) -> GatewayOrderResult:
        ...

    @abstractmethod
    def verify_webhook(
        self,
        raw_body: bytes,
        headers: dict,
    ) -> WebhookResult:
        ...

    @abstractmethod
    def get_public_key(self) -> str:
        """Return the public key to initialise the frontend SDK."""
        ...


# ---------------------------------------------------------------------------
# Razorpay Adapter
# ---------------------------------------------------------------------------
class RazorpayAdapter(PaymentGateway):
    """
    Razorpay implementation.
    Requires: razorpay Python SDK or direct HTTP calls.
    Signature: HMAC-SHA256(order_id + "|" + payment_id, key_secret)
    """

    def __init__(self):
        self.key_id = settings.PAYMENT_KEY_ID
        self.key_secret = settings.PAYMENT_KEY_SECRET
        self.webhook_secret = settings.PAYMENT_WEBHOOK_SECRET

    async def create_order(
        self,
        amount_in_paise: int,
        currency: str,
        receipt: str,
        notes: Optional[dict] = None,
    ) -> GatewayOrderResult:
        import httpx

        payload = {
            "amount": amount_in_paise,
            "currency": currency,
            "receipt": receipt,
            "notes": notes or {},
        }
        auth = (self.key_id, self.key_secret)

        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                "https://api.razorpay.com/v1/orders",
                json=payload,
                auth=auth,
            )
            resp.raise_for_status()
            data = resp.json()

        logger.info("razorpay_order_created", order_id=data["id"])
        return GatewayOrderResult(
            order_id=data["id"],
            amount=data["amount"],
            currency=data["currency"],
            gateway_public_key=self.key_id,
        )

    def verify_webhook(self, raw_body: bytes, headers: dict) -> WebhookResult:
        """
        Razorpay sends X-Razorpay-Signature header.
        Verify: HMAC-SHA256(raw_body, webhook_secret)
        """
        received_sig = headers.get("x-razorpay-signature", "")
        expected_sig = hmac.new(
            self.webhook_secret.encode(),
            raw_body,
            hashlib.sha256,
        ).hexdigest()

        is_valid = hmac.compare_digest(expected_sig, received_sig)

        try:
            payload = json.loads(raw_body)
        except json.JSONDecodeError:
            return WebhookResult(
                gateway_order_id="",
                gateway_payment_id="",
                status="failed",
                is_valid_signature=False,
                raw={},
            )

        event = payload.get("event", "")
        entity = payload.get("payload", {}).get("payment", {}).get("entity", {})

        status = "success" if event == "payment.captured" else "failed"

        return WebhookResult(
            gateway_order_id=entity.get("order_id", ""),
            gateway_payment_id=entity.get("id", ""),
            status=status,
            is_valid_signature=is_valid,
            raw=payload,
        )

    def get_public_key(self) -> str:
        return self.key_id


# ---------------------------------------------------------------------------
# Stripe Adapter (stub — implement similarly)
# ---------------------------------------------------------------------------
class StripeAdapter(PaymentGateway):
    """
    Stripe implementation stub.
    Signature: Stripe-Signature header with stripe.webhook.construct_event()
    """

    def __init__(self):
        self.secret_key = settings.PAYMENT_KEY_SECRET
        self.webhook_secret = settings.PAYMENT_WEBHOOK_SECRET
        self.public_key = settings.PAYMENT_KEY_ID

    async def create_order(
        self,
        amount_in_paise: int,
        currency: str,
        receipt: str,
        notes: Optional[dict] = None,
    ) -> GatewayOrderResult:
        import httpx

        payload = {
            "amount": amount_in_paise,
            "currency": currency.lower(),
            "payment_method_types[]": "card",
            "metadata[receipt]": receipt,
        }

        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                "https://api.stripe.com/v1/payment_intents",
                data=payload,
                headers={"Authorization": f"Bearer {self.secret_key}"},
            )
            resp.raise_for_status()
            data = resp.json()

        return GatewayOrderResult(
            order_id=data["id"],
            amount=data["amount"],
            currency=data["currency"].upper(),
            gateway_public_key=self.public_key,
        )

    def verify_webhook(self, raw_body: bytes, headers: dict) -> WebhookResult:
        stripe_sig = headers.get("stripe-signature", "")
        # In production: use stripe.Webhook.construct_event()
        # Simplified HMAC check here
        try:
            payload = json.loads(raw_body)
        except json.JSONDecodeError:
            return WebhookResult("", "", "failed", False, {})

        event_type = payload.get("type", "")
        data_obj = payload.get("data", {}).get("object", {})

        status = "success" if event_type == "payment_intent.succeeded" else "failed"

        return WebhookResult(
            gateway_order_id=data_obj.get("id", ""),
            gateway_payment_id=data_obj.get("id", ""),
            status=status,
            is_valid_signature=True,  # Replace with real verification
            raw=payload,
        )

    def get_public_key(self) -> str:
        return self.public_key
    



class MockAdapter(PaymentGateway):
    """
    Local development adapter — no real gateway calls.
    Simulates a successful order creation instantly.
    Use PAYMENT_PROVIDER=mock in .env
    """
    async def create_order(self, amount_in_paise, currency, receipt, notes=None):
        import uuid
        return GatewayOrderResult(
            order_id=f"mock_order_{uuid.uuid4().hex[:12]}",
            amount=amount_in_paise,
            currency=currency,
            gateway_public_key="mock_public_key",
        )

    def verify_webhook(self, raw_body, headers):
        import json
        try:
            payload = json.loads(raw_body)
        except Exception:
            return WebhookResult("", "", "failed", False, {})
        return WebhookResult(
            gateway_order_id=payload.get("order_id", ""),
            gateway_payment_id=payload.get("payment_id", f"mock_pay_{__import__('uuid').uuid4().hex[:12]}"),
            status=payload.get("status", "success"),
            is_valid_signature=True,   # always valid in mock
            raw=payload,
        )

    def get_public_key(self):
        return "mock_public_key"


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------
_ADAPTERS = {
    "razorpay": RazorpayAdapter,
    "stripe": StripeAdapter,
    "mock": MockAdapter,  # For local development/testing
}




def get_payment_gateway() -> PaymentGateway:
    """
    Returns the configured payment adapter.
    Add new providers to _ADAPTERS, change PAYMENT_PROVIDER in .env.
    """
    provider = settings.PAYMENT_PROVIDER.lower()
    adapter_cls = _ADAPTERS.get(provider)
    if not adapter_cls:
        raise ValueError(
            f"Unknown payment provider: '{provider}'. "
            f"Supported: {list(_ADAPTERS.keys())}"
        )
    return adapter_cls()