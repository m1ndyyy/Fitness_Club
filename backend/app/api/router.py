from fastapi import APIRouter

from app.api.routes import (
    admin, attendance, auth, bookings, catalog, health, schedule, staff, workflows,
)

router = APIRouter(prefix="/api/v1")
router.include_router(health.router)
router.include_router(schedule.router)
router.include_router(auth.router)
router.include_router(catalog.router)
router.include_router(bookings.router)
router.include_router(attendance.router)
router.include_router(admin.router)
router.include_router(staff.router)
router.include_router(workflows.router)
