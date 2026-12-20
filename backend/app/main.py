from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException

from app.api.errors import ErrorResponse, InvalidRequest, SafeErrors, http_error, validation_error
from app.api.router import router
from app.core.config import settings

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="REST API фитнес-клуба. Для проверки доступности используйте /api/v1/health.",
    debug=settings.debug,
)
app.add_exception_handler(HTTPException, http_error)
app.add_exception_handler(RequestValidationError, validation_error)
app.add_middleware(SafeErrors)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[str(url).rstrip("/") for url in settings.cors_origins],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
    expose_headers=["WWW-Authenticate", "Allow"],
)
app.include_router(router, responses={
    422: {"model": InvalidRequest, "description": "Ошибка входных данных"},
    500: {"model": ErrorResponse, "description": "Внутренняя ошибка сервера"},
})
