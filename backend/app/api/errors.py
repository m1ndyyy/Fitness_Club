import logging

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger(__name__)


class ErrorResponse(BaseModel):
    detail: str


class ValidationIssue(BaseModel):
    loc: list[str | int]
    type: str


class InvalidRequest(ErrorResponse):
    errors: list[ValidationIssue]


async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
    messages = {"Not Found": "Маршрут не найден", "Method Not Allowed": "Метод не поддерживается"}
    detail = messages.get(exc.detail, exc.detail) if isinstance(exc.detail, str) else "Ошибка запроса"
    return JSONResponse({"detail": detail}, status_code=exc.status_code, headers=exc.headers)


async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    issues = []
    for error in exc.errors():
        loc = list(error["loc"])
        if error["type"] == "extra_forbidden":
            loc = loc[:-1]
        issues.append({"loc": loc, "type": error["type"]})
    return JSONResponse({"detail": "Проверьте параметры запроса", "errors": issues}, status_code=422)


class SafeErrors:
    """Обрабатывает сбои внутри CORS, не выдавая клиенту трассировку или данные SQL."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = False

        async def track(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, receive, track)
        except Exception as exc:
            if started:
                raise
            route = getattr(scope.get("route"), "path", "unknown")
            logger.error("%s %s: %s", scope["method"], route, type(exc).__name__)
            response = JSONResponse({"detail": "Внутренняя ошибка сервера"}, status_code=500)
            await response(scope, receive, send)
