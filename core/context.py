"""
请求级上下文 — 使用 contextvars 存储 trace_id / user_id / session_id / tenant_id
"""
import contextvars

trace_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("trace_id", default="")
user_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("user_id", default="")
session_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("session_id", default="")
tenant_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("tenant_id", default="default")


def get_trace_id() -> str:
    return trace_id_var.get()


def get_user_id() -> str:
    return user_id_var.get()


def get_session_id() -> str:
    return session_id_var.get()


def get_tenant_id() -> str:
    return tenant_id_var.get()


def set_trace_context(
    trace_id: str,
    user_id: str = "",
    session_id: str = "",
    tenant_id: str = "default",
) -> None:
    trace_id_var.set(trace_id)
    user_id_var.set(user_id)
    session_id_var.set(session_id)
    tenant_id_var.set(tenant_id)
