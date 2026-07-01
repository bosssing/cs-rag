"""
合规引擎 V2 — 多级合规检查引擎。

pre_filter 用 Aho-Corasick 自动机替代简单关键词匹配，百万词库毫秒级匹配；
命中 pre_filter 直接 block，不命中才走 LLM review；
external_api 预留阿里云/网易易盾接口适配器；
违规记录异步写入 AuditLog 表。
"""
import asyncio
import os
from typing import Dict, List, Optional

from core.logging import get_logger

logger = get_logger(__name__)

try:
    import ahocorasick
    _HAS_AHOCORASICK = True
except ImportError:
    _HAS_AHOCORASICK = False


# ---------------------------------------------------------------------------
# AC 自动机
# ---------------------------------------------------------------------------

def _build_automaton(words: List[str]):
    """构建 Aho-Corasick 自动机。"""
    if not _HAS_AHOCORASICK:
        return None
    automaton = ahocorasick.Automaton()
    for idx, word in enumerate(words):
        automaton.add_word(word, (idx, word))
    automaton.make_automaton()
    return automaton


# ---------------------------------------------------------------------------
# 外部 API 适配器基类（预留）
# ---------------------------------------------------------------------------

class ExternalContentAPI:
    """外部内容安全 API 适配器基类（预留接口）。"""

    async def check_text(self, text: str) -> dict:
        """检查文本内容安全。返回 {"passed": bool, "reason": str, "details": dict}"""
        raise NotImplementedError


class AliyunContentAPI(ExternalContentAPI):
    """阿里云内容安全 API（预留）。"""

    async def check_text(self, text: str) -> dict:
        # 预留：调用阿里云内容安全 REST API
        return {"passed": True, "reason": "aliyun adapter not implemented", "details": {}}


class NeteaseContentAPI(ExternalContentAPI):
    """网易易盾内容安全 API（预留）。"""

    async def check_text(self, text: str) -> dict:
        # 预留：调用网易易盾 REST API
        return {"passed": True, "reason": "netease adapter not implemented", "details": {}}


# ---------------------------------------------------------------------------
# 合规引擎 V2
# ---------------------------------------------------------------------------

class ComplianceEngineV2:
    """多级合规检查引擎。"""

    def __init__(
        self,
        sensitive_words_path: Optional[str] = None,
        external_api: Optional[ExternalContentAPI] = None,
    ):
        self._automaton = None
        self._sensitive_words: List[str] = []
        self.external_api = external_api

        if sensitive_words_path:
            self.load_sensitive_words(sensitive_words_path)

    # ---- 敏感词库加载 ----

    def load_sensitive_words(self, path: str) -> None:
        """从文件加载敏感词库，每行一个词，构建 AC 自动机。"""
        if not os.path.isfile(path):
            logger.warning(f"敏感词库文件不存在: {path}")
            return

        words: List[str] = []
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                w = line.strip()
                if w and not w.startswith("#"):
                    words.append(w)

        self._sensitive_words = words
        if _HAS_AHOCORASICK:
            self._automaton = _build_automaton(words)
            logger.info(f"已加载 {len(words)} 个敏感词到 AC 自动机")
        else:
            logger.warning(
                "ahocorasick 未安装，降级为线性关键词匹配。"
                "建议执行: pip install pyahocorasick"
            )

    # ---- pre_filter 层 ----

    def _pre_filter(self, text: str) -> Optional[Dict]:
        """AC 自动机匹配敏感词，命中返回 {"blocked": True, "matched": ...}，否则 None。"""
        if not text or not self._sensitive_words:
            return None

        if self._automaton is not None:
            # Aho-Corasick 匹配
            matched = []
            for end_idx, (idx, word) in self._automaton.iter(text):
                matched.append(word)
            if matched:
                return {
                    "blocked": True,
                    "matched_words": list(set(matched)),
                }
        else:
            # 降级：线性扫描
            matched = []
            for word in self._sensitive_words:
                if word in text:
                    matched.append(word)
            if matched:
                return {
                    "blocked": True,
                    "matched_words": matched,
                }

        return None

    # ---- 主检查入口 ----

    async def check_input(self, text: str, user_id: Optional[str] = None) -> dict:
        """检查用户输入。

        Returns
        -------
        dict
            {"passed": bool, "level": str, "reason": str, "action": "block"|"pass"}
        """
        # Level 1: pre_filter
        result = self._pre_filter(text)
        if result:
            await self.log_violation(
                user_id or "anonymous",
                text,
                "pre_filter",
                f"敏感词命中: {result.get('matched_words', [])}",
            )
            return {
                "passed": False,
                "level": "pre_filter",
                "reason": f"内容包含敏感词",
                "action": "block",
            }

        # Level 2: external_api（预留）
        if self.external_api:
            ext_result = await self.external_api.check_text(text)
            if not ext_result.get("passed", True):
                await self.log_violation(
                    user_id or "anonymous",
                    text,
                    "external_api",
                    ext_result.get("reason", "外部API检测不通过"),
                )
                return {
                    "passed": False,
                    "level": "external_api",
                    "reason": ext_result.get("reason", "内容安全检测不通过"),
                    "action": "block",
                }

        return {"passed": True, "level": "pre_filter", "reason": "", "action": "pass"}

    async def check_output(self, text: str) -> dict:
        """检查 LLM 输出。当前仅做 pre_filter，后续可扩展。"""
        result = self._pre_filter(text)
        if result:
            await self.log_violation(
                "system",
                text,
                "pre_filter_output",
                f"LLM 输出命中敏感词: {result.get('matched_words', [])}",
            )
            return {
                "passed": False,
                "level": "pre_filter",
                "reason": "LLM 输出包含违规内容",
                "action": "block",
            }
        return {"passed": True, "level": "pre_filter", "reason": "", "action": "pass"}

    async def check_both(
        self, user_input: str, llm_output: str, user_id: Optional[str] = None
    ) -> Dict[str, dict]:
        """同时对输入和输出做合规检查。"""
        in_result, out_result = await asyncio.gather(
            self.check_input(user_input, user_id),
            self.check_output(llm_output),
        )
        return {"input": in_result, "output": out_result}

    # ---- 审计日志 ----

    async def log_violation(
        self,
        user_id: str,
        text: str,
        level: str,
        reason: str,
    ) -> None:
        """违规记录写入审计日志（异步）。"""
        logger.warning(
            "[COMPLIANCE-VIOLATION] user=%s level=%s reason=%s text_preview=%s",
            user_id,
            level,
            reason,
            text[:200],
        )

        # 尝试写入数据库 AuditLog 表
        try:
            from models.audit import AuditLog
            from models.base import async_sessionmaker as _async_sessionmaker

            async with _async_sessionmaker() as session:
                log_entry = AuditLog(
                    user_id=user_id,
                    event_type="compliance_violation",
                    level=level,
                    detail={
                        "reason": reason,
                        "text_preview": text[:500],
                    },
                )
                session.add(log_entry)
                await session.commit()
        except Exception:
            logger.debug("AuditLog 写入跳过（数据库不可达或模型不存在）")
