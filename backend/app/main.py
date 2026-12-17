from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response

from app.api.router import router
from app.api.routes.auth import login
from app.core.config import settings

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="REST API фитнес-клуба. Для проверки доступности используйте /api/v1/health.",
    debug=settings.debug,
)
app.include_router(router)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError) -> Response:
    # При отсутствии поля FastAPI может включить в ошибку всё тело с паролем.
    if request.scope.get("endpoint") is login:
        return JSONResponse(status_code=422, content={"detail": "Проверьте почту и пароль"})
    return await request_validation_exception_handler(request, exc)
