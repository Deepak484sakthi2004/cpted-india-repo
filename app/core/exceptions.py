"""
app/core/exceptions.py
-----------------------
Application-level exception hierarchy.
All domain errors inherit from AppError so the global handler can catch them.
"""
from typing import Any, Optional


class AppError(Exception):
    """Base class for all application errors."""
    status_code: int = 500
    error_code: str = "INTERNAL_ERROR"

    def __init__(self, message: str, detail: Optional[Any] = None):
        self.message = message
        self.detail = detail
        super().__init__(message)


# ---------------------------------------------------------------------------
# Auth errors
# ---------------------------------------------------------------------------
class AuthError(AppError):
    status_code = 401
    error_code = "AUTH_ERROR"


class InvalidCredentialsError(AuthError):
    error_code = "INVALID_CREDENTIALS"

    def __init__(self):
        super().__init__("Invalid email or password")


class TokenExpiredError(AuthError):
    error_code = "TOKEN_EXPIRED"

    def __init__(self):
        super().__init__("Token has expired")


class TokenInvalidError(AuthError):
    error_code = "TOKEN_INVALID"

    def __init__(self):
        super().__init__("Token is invalid")


class AccessDeniedError(AppError):
    status_code = 403
    error_code = "ACCESS_DENIED"

    def __init__(self, message: str = "Access denied"):
        super().__init__(message)


class NoPurchaseError(AccessDeniedError):
    error_code = "NO_PURCHASE"

    def __init__(self):
        super().__init__("You must purchase a course before accessing this resource")


# ---------------------------------------------------------------------------
# Resource errors
# ---------------------------------------------------------------------------
class NotFoundError(AppError):
    status_code = 404
    error_code = "NOT_FOUND"

    def __init__(self, resource: str, identifier: Any = None):
        msg = f"{resource} not found"
        if identifier:
            msg = f"{resource} '{identifier}' not found"
        super().__init__(msg)


class ConflictError(AppError):
    status_code = 409
    error_code = "CONFLICT"


class UserAlreadyExistsError(ConflictError):
    error_code = "USER_EXISTS"

    def __init__(self, email: str):
        super().__init__(f"User with email '{email}' already exists")


# ---------------------------------------------------------------------------
# Payment errors
# ---------------------------------------------------------------------------
class PaymentError(AppError):
    status_code = 402
    error_code = "PAYMENT_ERROR"


class PaymentVerificationError(PaymentError):
    error_code = "PAYMENT_VERIFICATION_FAILED"

    def __init__(self):
        super().__init__("Payment signature verification failed")


class PaymentAlreadyProcessedError(PaymentError):
    error_code = "PAYMENT_DUPLICATE"

    def __init__(self, payment_id: str):
        super().__init__(f"Payment '{payment_id}' has already been processed")


# ---------------------------------------------------------------------------
# Validation errors
# ---------------------------------------------------------------------------
class ValidationError(AppError):
    status_code = 422
    error_code = "VALIDATION_ERROR"