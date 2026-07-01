"""兼容包装：从 config/ 导入配置，保证旧代码 ``from config import settings`` 仍有效。"""

from config import settings

__all__ = ["settings"]
