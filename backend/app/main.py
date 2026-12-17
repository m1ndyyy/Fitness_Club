from fastapi import FastAPI

from app.api.router import router
from app.core.config import settings

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="REST API фитнес-клуба. Для проверки доступности используйте /api/v1/health.",
    debug=settings.debug,
)
app.include_router(router)
