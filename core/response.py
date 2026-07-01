"""
统一响应格式
"""
from typing import Any, List, Optional, Generic, TypeVar
from pydantic import BaseModel, Field

T = TypeVar("T")


class APIResponse(BaseModel):
    """标准 API 响应模型"""
    code: int = 200
    data: Any = None
    message: str = "ok"
    request_id: str = ""


def success_response(data: Any = None, message: str = "ok") -> dict:
    """成功响应工厂"""
    from .context import get_trace_id

    return APIResponse(
        code=200,
        data=data,
        message=message,
        request_id=get_trace_id(),
    ).model_dump()


def error_response(code: int, message: str, status_code: int = 200) -> dict:
    """错误响应工厂"""
    from .context import get_trace_id

    return APIResponse(
        code=code,
        data=None,
        message=message,
        request_id=get_trace_id(),
    ).model_dump()


def paginated_response(
    items: List[Any],
    total: int,
    page: int,
    page_size: int,
) -> dict:
    """分页响应工厂"""
    from .context import get_trace_id

    return APIResponse(
        code=200,
        data={
            "items": items,
            "total": total,
            "page": page,
            "page_size": page_size,
            "pages": (total + page_size - 1) // page_size if page_size > 0 else 0,
        },
        message="ok",
        request_id=get_trace_id(),
    ).model_dump()
