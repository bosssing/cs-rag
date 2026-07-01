from typing import Dict, Any, List, Optional
from datetime import datetime
import uuid
import json

from config import settings


class DialogueState:
    def __init__(self, session_id: str):
        self.session_id = session_id
        self.created_at = datetime.now().isoformat()
        self.updated_at = datetime.now().isoformat()
        self.history: List[Dict[str, Any]] = []
        self.state: Dict[str, Any] = {}
        self.entities: Dict[str, Any] = {}
        self.intent_history: List[str] = []

    def add_message(self, role: str, content: str, metadata: Dict[str, Any] = None):
        self.history.append({
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat(),
            "metadata": metadata or {}
        })
        self.updated_at = datetime.now().isoformat()

    def get_messages_list(self) -> List[Dict[str, Any]]:
        """返回标准消息列表，供 LLM 上下文窗口管理使用"""
        return [
            {"role": msg["role"], "content": msg["content"]}
            for msg in self.history
        ]

    def get_context(self, max_turns: int = 5) -> str:
        recent = self.history[-max_turns * 2:] if max_turns > 0 else self.history
        context = []
        for msg in recent:
            role_name = "用户" if msg["role"] == "user" else "客服"
            context.append(f"{role_name}: {msg['content']}")
        return "\n".join(context)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "history": self.history,
            "state": self.state,
            "entities": self.entities,
            "intent_history": self.intent_history
        }


class DialogueStateManager:
    def __init__(self):
        self.sessions: Dict[str, DialogueState] = {}

    def create_session(self, session_id: str = None) -> str:
        if session_id is None:
            session_id = str(uuid.uuid4())
        self.sessions[session_id] = DialogueState(session_id)
        return session_id

    def get_session(self, session_id: str) -> Optional[DialogueState]:
        return self.sessions.get(session_id)

    def get_or_create_session(self, session_id: str = None) -> DialogueState:
        if session_id and session_id in self.sessions:
            return self.sessions[session_id]
        new_id = self.create_session(session_id)
        return self.sessions[new_id]

    def delete_session(self, session_id: str) -> bool:
        if session_id in self.sessions:
            del self.sessions[session_id]
            return True
        return False

    def clear_all_sessions(self):
        self.sessions.clear()

    def get_all_sessions(self) -> List[Dict[str, Any]]:
        return [s.to_dict() for s in self.sessions.values()]


# 全局单例
_state_manager: Optional[DialogueStateManager] = None


def get_state_manager() -> DialogueStateManager:
    """获取状态管理器单例（内存版）"""
    global _state_manager
    if _state_manager is None:
        backend = settings.STATE_BACKEND
        if backend == "redis":
            try:
                from core.redis_client import RedisClient
                from .redis_state import RedisDialogueState
                _state_manager = RedisDialogueState()
                return _state_manager
            except (ImportError, Exception):
                pass
        _state_manager = DialogueStateManager()
    return _state_manager
