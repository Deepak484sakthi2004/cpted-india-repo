"""
app/main.py
-----------
FastAPI application factory.
Uses create_app() pattern to support multiple environments
and simplify testing (test fixtures call create_app()).
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.logging import get_logger, setup_logging
from app.db.session import close_db
from app.middleware.exception_handler import register_exception_handlers
from app.middleware.logging_middleware import RequestLoggingMiddleware

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    setup_logging()
    logger.info(
        "application_starting",
        env=settings.APP_ENV,
        version=settings.APP_VERSION,
    )
    yield
    # Shutdown
    await close_db()
    logger.info("application_stopped")


def create_app() -> FastAPI:
    """
    Application factory.
    Creates and configures the FastAPI app with all middleware and routes.
    """
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        docs_url="/docs" if not settings.is_production else None,
        redoc_url="/redoc" if not settings.is_production else None,
        openapi_url="/openapi.json" if not settings.is_production else None,
        lifespan=lifespan,
    )

    # -----------------------------------------------------------------
    # Rate limiting (slowapi wraps Redis or in-memory)
    # -----------------------------------------------------------------
    limiter = Limiter(
        key_func=get_remote_address,
        default_limits=[f"{settings.RATE_LIMIT_PER_MINUTE}/minute"],
    )
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    app.add_middleware(SlowAPIMiddleware)

    # -----------------------------------------------------------------
    # CORS
    # -----------------------------------------------------------------
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=settings.CORS_ALLOW_CREDENTIALS,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )

    # -----------------------------------------------------------------
    # Trusted hosts (prevents Host header injection)
    # -----------------------------------------------------------------
    if settings.is_production:
        app.add_middleware(
            TrustedHostMiddleware,
            allowed_hosts=settings.ALLOWED_HOSTS,
        )

    # -----------------------------------------------------------------
    # Request logging
    # -----------------------------------------------------------------
    app.add_middleware(RequestLoggingMiddleware)

    # -----------------------------------------------------------------
    # Exception handlers
    # -----------------------------------------------------------------
    register_exception_handlers(app)

    # -----------------------------------------------------------------
    # Routes
    # -----------------------------------------------------------------
    app.include_router(api_router)

    # Health check — always available
    @app.get("/health", tags=["Health"])
    async def health():
        return {
            "status": "ok",
            "version": settings.APP_VERSION,
            "env": settings.APP_ENV,
        }

    return app


# Create the app instance (used by gunicorn/uvicorn)
app = create_app()