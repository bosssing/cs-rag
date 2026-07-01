"""
LLM 调用并发控制器 — 基于 asyncio.Semaphore 限制并发 LLM 调用数。
"""
import asyncio
from contextlib import asynccontextmanager
from typing import Optional

from core.logging import get_logger

logger = get_logger(__name__)


class LLMConcurrencyLimiter:
    """LLM 调用并发控制器。

    使用 asyncio.Semaphore 限制同时进行的 LLM API 调用数，
    防止突发流量导致外部 API 过载、触发限流。
    """

    def __init__(self, max_concurrent: int = 50):
        self.max_concurrent = max_concurrent
        self._semaphore: Optional[asyncio.Semaphore] = None

    @property
    def semaphore(self) -> asyncio.Semaphore:
        if self._semaphore is None:
            self._semaphore = asyncio.Semaphore(self.max_concurrent)
        return self._semaphore

    async def acquire(self, timeout: float = 120) -> bool:
        """尝试获取信号量许可。

        Returns
        -------
        bool
            True 表示获取成功，False 表示超时。
        """
        try:
            await asyncio.wait_for(self.semaphore.acquire(), timeout=timeout)
            return True
        except asyncio.TimeoutError:
            logger.warning(f"LLM 并发信号量获取超时 ({timeout}s)，max_concurrent={self.max_concurrent}")
            return False

    async def release(self) -> None:
        """释放信号量许可。"""
        self.semaphore.release()

    @asynccontextmanager
    async def limit(self, timeout: float = 120):
        """上下文管理器：限制 LLM 并发调用数。

        Usage
        -----
        async with limiter.limit():
            result = await llm.ainvoke(...)
        """
        acquired = await self.acquire(timeout=timeout)
        if not acquired:
            raise RuntimeError(
                f"LLM 并发信号量获取超时 ({timeout}s)，当前 max_concurrent={self.max_concurrent}"
            )
        try:
            yield
        finally:
            self.release()
