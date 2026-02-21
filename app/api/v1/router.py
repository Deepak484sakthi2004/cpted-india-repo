"""
app/api/v1/router.py
--------------------
Aggregates all v1 endpoint routers.
"""
from fastapi import APIRouter

from app.api.v1.endpoints.admin import router as admin_router
from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.courses_public import router as courses_router
from app.api.v1.endpoints.payments import router as payments_router
from app.api.v1.endpoints.student import router as student_router

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(auth_router)
api_router.include_router(courses_router)
api_router.include_router(payments_router)
api_router.include_router(student_router)
api_router.include_router(admin_router)