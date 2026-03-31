"""Global exception handlers for the FastAPI application.

错误响应格式与 shared/schemas/error_codes.json 保持一致：
{"code": "ERROR_CODE", "message": "人类可读消息", "detail": {...}}
"""

import logging

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, NoResultFound

logger = logging.getLogger(__name__)


class AppError(Exception):
    """Application-level error with structured response."""

    def __init__(
        self,
        code: str = "BAD_REQUEST",
        message: str = "Bad request",
        status_code: int = 400,
        detail: dict[str, object] | None = None,
    ) -> None:
        self.code = code
        self.message = message
        self.status_code = status_code
        self.detail = detail
        super().__init__(message)


class UnauthorizedError(AppError):
    def __init__(self, code: str = "UNAUTHORIZED", message: str = "未认证或认证已过期", detail: dict[str, object] | None = None) -> None:
        super().__init__(code=code, message=message, status_code=401, detail=detail)


class NotFoundError(AppError):
    def __init__(self, message: str = "资源不存在", detail: dict[str, object] | None = None) -> None:
        super().__init__(
            code="RESOURCE_NOT_FOUND", message=message, status_code=404, detail=detail
        )


class ForbiddenError(AppError):
    def __init__(self, code: str = "PERMISSION_DENIED", message: str = "没有操作权限", detail: dict[str, object] | None = None) -> None:
        super().__init__(code=code, message=message, status_code=403, detail=detail)


class ConflictError(AppError):
    def __init__(self, message: str = "资源冲突", detail: dict[str, object] | None = None) -> None:
        super().__init__(
            code="RESOURCE_CONFLICT", message=message, status_code=409, detail=detail
        )


class BusinessError(AppError):
    def __init__(self, code: str = "BUSINESS_RULE_VIOLATION", message: str = "业务规则校验失败", detail: dict[str, object] | None = None) -> None:
        super().__init__(code=code, message=message, status_code=422, detail=detail)


def _error_body(code: str, message: str, detail: dict[str, object] | None = None) -> dict[str, object]:
    body: dict[str, object] = {"code": code, "message": message}
    if detail is not None:
        body["detail"] = detail
    return body


def register_exception_handlers(app: FastAPI) -> None:
    """Attach global exception handlers to the FastAPI app."""

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        # 仅 5xx 级别的 AppError 记录日志；4xx 属正常业务流程，由业务代码按需记录
        if exc.status_code >= 500:
            logger.error("AppError %s: [%s] %s %s detail=%s", exc.status_code, exc.code, request.method, request.url.path, exc.detail)
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_body(exc.code, exc.message, exc.detail),
        )

    @app.exception_handler(NoResultFound)
    async def not_found_handler(_request: Request, _exc: NoResultFound) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content=_error_body("RESOURCE_NOT_FOUND", "资源不存在"),
        )

    @app.exception_handler(IntegrityError)
    async def integrity_error_handler(request: Request, exc: IntegrityError) -> JSONResponse:
        logger.warning("IntegrityError: %s %s — %s", request.method, request.url.path, exc)
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=_error_body("DUPLICATE_ENTRY", "数据重复"),
        )

    @app.exception_handler(Exception)
    async def generic_error_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled exception: %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_body("INTERNAL_ERROR", "服务端内部错误"),
        )
