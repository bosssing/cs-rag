"""
全局连接池配置 — 统一管理数据库 / Redis / HTTP 客户端连接池参数。
"""


class PoolConfig:
    """全局连接池配置。"""

    # ---- 数据库连接池（asyncpg）----
    DB_POOL_SIZE: int = 20           # 连接池大小
    DB_MAX_OVERFLOW: int = 40        # 最大溢出连接
    DB_POOL_TIMEOUT: int = 30        # 获取连接超时（秒）
    DB_POOL_RECYCLE: int = 3600      # 连接回收时间（秒）

    # ---- Redis 连接池 ----
    REDIS_POOL_SIZE: int = 50
    REDIS_POOL_TIMEOUT: int = 10

    # ---- HTTP 客户端连接池（httpx）----
    HTTP_POOL_SIZE: int = 100
    HTTP_POOL_MAX_KEEPALIVE: int = 20

    # ---- LLM 并发信号量（防止 API 过载）----
    LLM_MAX_CONCURRENT: int = 50     # 最大并发 LLM 调用数
    LLM_SEMAPHORE_TIMEOUT: int = 120  # 获取信号量超时（秒）
