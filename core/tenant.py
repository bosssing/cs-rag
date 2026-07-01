"""
多租户隔离中间件，基于 JWT token 中的 tenant_id。

从 Authorization header 提取 Bearer token，解码 JWT 获取 tenant_id，
通过 contextvars 传递到请求上下文中。未认证用户返回 'default'。
"""
import contextvars
from typing import Optional

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from config import settings
from core.logging import get_logger

logger = get_logger(__name__)

# 请求级 tenant_id 上下文变量
_tenant_var: contextvars.ContextVar[str] = contextvars.ContextVar("tenant_id", default="default")


def get_current_tenant() -> str:
    """从 contextvars 获取当前请求的 tenant_id。"""
    return _tenant_var.get()


async def extract_tenant(request: Request) -> str:
    """从 JWT token 提取 tenant_id，未认证用户返回 'default'。"""
    auth_header = request.headers.get("Authorization", "")
    if not auth_header or not auth_header.startswith("Bearer "):
        return "default"

    token = auth_header[7:]
    try:
        import jwt
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            options={"verify_exp": True},
        )
        return payload.get("tenant_id", "default")
    except ImportError:
        logger.debug("PyJWT 未安装，tenant_id 回退为 default")
        return "default"
    except Exception as e:
        logger.debug(f"JWT 解析失败: {e}")
        return "default"


class TenantMiddleware(BaseHTTPMiddleware):
    """多租户隔离中间件。"""

    async def dispatch(
        self,
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        tenant_id = await extract_tenant(request)
        _tenant_var.set(tenant_id)
        request.state.tenant_id = tenant_id

        response = await call_next(request)
        response.headers["X-Tenant-Id"] = tenant_id
        return response
