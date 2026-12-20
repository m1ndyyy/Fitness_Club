from fastapi import APIRouter, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.repositories.users import get_engine
from app.schemas.health import HealthResponse

router = APIRouter(tags=["Диагностика"])


@router.get("/health", summary="Проверить доступность API", response_description="Сервер доступен")
def health() -> HealthResponse:
    """Проверяет работу приложения без обращения к базе данных."""
    return HealthResponse(status="ok")


@router.get("/ready", summary="Проверить готовность базы данных")
def readiness() -> dict[str, str]:
    """Проверяет, что API может выполнить запрос к основной базе данных."""
    engine = get_engine()
    if engine is None:
        raise HTTPException(status_code=503, detail="База данных не настроена.")
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="База данных недоступна.") from None
    return {"status": "ready", "database": "connected"}
