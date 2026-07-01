"""
上下文窗口智能管理器 — 按 token 数精确控制。

使用 tiktoken 精确计数；trim 策略为保留 system 消息 + 最近 N 条直到 token 不超限；
预留 summarize_history 接口供后续集成 LLM 摘要。
"""
from typing import Dict, List, Optional

try:
    import tiktoken
    _HAS_TIKTOKEN = True
except ImportError:
    _HAS_TIKTOKEN = False

from config import settings


class ContextManager:
    """上下文窗口管理器，按 token 数精确控制。"""

    def __init__(
        self,
        max_tokens: int = 4096,
        reserve_tokens: int = 1024,
        model_name: str = "gpt-4",
    ):
        """
        Parameters
        ----------
        max_tokens : int
            上下文窗口总上限。
        reserve_tokens : int
            为系统提示词和回答预留的 token 数。
        model_name : str
            tiktoken 模型名，DeepSeek 兼容 gpt-4 编码。
        """
        self.max_tokens = max_tokens
        self.reserve_tokens = reserve_tokens
        self.model_name = model_name

        if _HAS_TIKTOKEN:
            try:
                self.encoder = tiktoken.encoding_for_model(model_name)
            except KeyError:
                # 模型不在 tiktoken 已知列表时降级为 cl100k_base
                self.encoder = tiktoken.get_encoding("cl100k_base")
        else:
            self.encoder = None

    # ------------------------------------------------------------------
    # Token 计数
    # ------------------------------------------------------------------

    def _estimate_tokens_fallback(self, text: str) -> int:
        """无 tiktoken 时的粗略估算：英文 ~4 chars/token，中文 ~1.5 chars/token。"""
        if not text:
            return 0
        chinese = sum(1 for ch in text if '\u4e00' <= ch <= '\u9fff')
        english = len(text) - chinese
        return int(chinese / 1.5 + english / 4)

    def count_tokens(self, text: str) -> int:
        if self.encoder is not None:
            return len(self.encoder.encode(text))
        return self._estimate_tokens_fallback(text)

    def count_messages_tokens(self, messages: List[Dict]) -> int:
        """计算 messages 列表的总 token 数（含 role 开销）。"""
        if self.encoder is not None:
            # 复用 tiktoken 内置的消息计数（每条消息有固定 overhead）
            total = 0
            for msg in messages:
                total += len(self.encoder.encode(msg.get("role", "")))
                content = msg.get("content", "")
                if isinstance(content, str):
                    total += len(self.encoder.encode(content))
                elif isinstance(content, list):
                    # 多模态消息（图片 url 等），只统计 text 部分
                    for part in content:
                        if isinstance(part, dict) and part.get("type") == "text":
                            total += len(self.encoder.encode(part.get("text", "")))
                total += 4  # 每条消息的格式 overhead
            return total + 2  # 整体 overhead
        else:
            total = 0
            for msg in messages:
                total += self._estimate_tokens_fallback(msg.get("role", ""))
                content = msg.get("content", "")
                if isinstance(content, str):
                    total += self._estimate_tokens_fallback(content)
            return total

    # ------------------------------------------------------------------
    # 裁剪策略
    # ------------------------------------------------------------------

    def trim_history(self, messages: List[Dict]) -> List[Dict]:
        """超过 max_tokens 时从最早消息开始裁剪，保留 system 消息和最近消息。

        策略：始终保留 role=='system' 的消息，从其余消息中从旧到新裁剪，
        直到 total_tokens <= max_tokens - reserve_tokens。
        """
        if not messages:
            return []

        available = self.max_tokens - self.reserve_tokens
        if available <= 0:
            available = self.max_tokens

        system_msgs = [m for m in messages if m.get("role") == "system"]
        non_system = [m for m in messages if m.get("role") != "system"]

        system_tokens = self.count_messages_tokens(system_msgs)
        reserved = available - system_tokens
        if reserved <= 0:
            # 系统消息本身已超限，只能保留系统消息
            return system_msgs

        # 从尾部（最近）往前保留
        kept: List[Dict] = []
        kept_tokens = 0
        for msg in reversed(non_system):
            msg_tokens = self.count_messages_tokens([msg])
            if kept_tokens + msg_tokens > reserved:
                break
            kept.insert(0, msg)
            kept_tokens += msg_tokens

        return system_msgs + kept

    # ------------------------------------------------------------------
    # 构建最终上下文
    # ------------------------------------------------------------------

    def build_context(
        self,
        system_prompt: str,
        history: List[Dict],
        user_query: str,
        customer_profile: Optional[dict] = None,
    ) -> List[Dict]:
        """构建最终 messages 列表：系统提示词 + 裁剪后的历史 + 当前查询。"""
        messages: List[Dict] = []

        # 系统提示词
        full_system = system_prompt
        if customer_profile:
            profile_text = self._format_profile(customer_profile)
            full_system = f"{system_prompt}\n\n【客户画像】\n{profile_text}"
        messages.append({"role": "system", "content": full_system})

        # 历史消息（trim）
        for msg in history:
            messages.append({"role": msg.get("role", "user"), "content": msg.get("content", "")})

        messages = self.trim_history(messages)

        # 当前用户查询
        messages.append({"role": "user", "content": user_query})

        return messages

    # ------------------------------------------------------------------
    # 摘要接口（预留）
    # ------------------------------------------------------------------

    async def summarize_history(self, messages: List[Dict]) -> str:
        """超长对话时生成摘要，压缩历史。

        Notes
        -----
        当前为预留接口，返回空字符串。上层调用时可集成 LLM 来实现实际摘要逻辑。
        """
        return ""  # 预留：后续可调用 LLM 生成摘要

    # ------------------------------------------------------------------
    # 客户画像注入
    # ------------------------------------------------------------------

    def inject_customer_profile(
        self, messages: List[Dict], profile: dict
    ) -> List[Dict]:
        """将客户画像（等级、历史问题标签等）注入系统提示词。"""
        if not profile:
            return messages

        profile_text = self._format_profile(profile)

        for i, msg in enumerate(messages):
            if msg.get("role") == "system":
                original = msg.get("content", "")
                messages[i] = {
                    "role": "system",
                    "content": f"{original}\n\n【客户画像】\n{profile_text}",
                }
                return messages

        # 没有 system 消息时，在头部插入
        messages.insert(0, {"role": "system", "content": f"【客户画像】\n{profile_text}"})
        return messages

    # ------------------------------------------------------------------
    # 工具方法
    # ------------------------------------------------------------------

    @staticmethod
    def _format_profile(profile: dict) -> str:
        lines = []
        if "level" in profile:
            lines.append(f"- 会员等级: {profile['level']}")
        if "tags" in profile:
            tags = profile["tags"]
            if isinstance(tags, list):
                lines.append(f"- 标签: {', '.join(tags)}")
            else:
                lines.append(f"- 标签: {tags}")
        if "history_topics" in profile:
            topics = profile["history_topics"]
            if isinstance(topics, list):
                lines.append(f"- 历史咨询主题: {', '.join(topics)}")
        if "note" in profile:
            lines.append(f"- 备注: {profile['note']}")
        return "\n".join(lines) if lines else ""
