from fastapi import APIRouter

from app.schemas.health import HealthResponse

router = APIRouter(tags=["Диагностика"])


@router.get("/health", summary="Проверить доступность API", response_description="Сервер доступен")
def health() -> HealthResponse:
    """Проверяет работу приложения без обращения к базе данных."""
    return HealthResponse(status="ok")
