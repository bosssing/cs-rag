"""
全局中间件：TraceMiddleware + ExceptionHandlerMiddleware
"""
import uuid
import time
import logging
from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from pydantic import ValidationError

from .context import set_trace_context, get_trace_id
from .response import APIResponse, error_response

logger = logging.getLogger(__name__)


class TraceMiddleware(BaseHTTPMiddleware):
    """
    为每个请求生成 trace_id，注入上下文，响应头返回 X-Trace-Id。
    """

    async def dispatch(self, request: Request, call_next):
        trace_id = request.headers.get("X-Trace-Id") or str(uuid.uuid4())
        user_id = request.headers.get("X-User-Id", "")
        session_id = request.headers.get("X-Session-Id", "")
        set_trace_context(trace_id=trace_id, user_id=user_id, session_id=session_id)

        start_time = time.time()
        response = await call_next(request)
        process_time = time.time() - start_time

        response.headers["X-Trace-Id"] = trace_id
        response.headers["X-Process-Time"] = f"{process_time:.4f}"

        logger.info(
            "%s %s - %s (%.2fms)",
            request.method,
            request.url.path,
            response.status_code,
            process_time * 1000,
        )
        return response


class ExceptionHandlerMiddleware(BaseHTTPMiddleware):
    """
    全局异常中间件：捕获所有未处理异常，返回标准化 JSON。
    """

    async def dispatch(self, request: Request, call_next):
        try:
            return await call_next(request)
        except Exception as exc:
            trace_id = get_trace_id() or str(uuid.uuid4())

            # Pydantic 校验错误 → 422
            if isinstance(exc, ValidationError):
                return JSONResponse(
                    status_code=422,
                    content=APIResponse(
                        code=422,
                        data=None,
                        message=f"请求参数校验失败: {str(exc)}",
                        request_id=trace_id,
                    ).model_dump(),
                )

            # FastAPI HTTPException
            if isinstance(exc, HTTPException):
                return JSONResponse(
                    status_code=exc.status_code,
                    content=APIResponse(
                        code=exc.status_code,
                        data=None,
                        message=str(exc.detail),
                        request_id=trace_id,
                    ).model_dump(),
                )

            # 未知异常 → 500
            logger.exception(
                "未处理异常: %s %s",
                request.method,
                request.url.path,
            )
            return JSONResponse(
                status_code=500,
                content=APIResponse(
                    code=500,
                    data=None,
                    message="服务器内部错误，请稍后重试",
                    request_id=trace_id,
                ).model_dump(),
            )
