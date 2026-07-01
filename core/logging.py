"""
结构化日志系统
- JSON 格式（生产）/ 彩色文本格式（开发）自动切换
- 每个请求注入 trace_id
- 按天切割日志文件到 logs/ 目录
- 提供 get_logger(__name__) 工厂函数
"""
import logging
import sys
import os
from logging.handlers import TimedRotatingFileHandler
from config import settings
from .context import get_trace_id, get_user_id, get_session_id


class TraceFormatter(logging.Formatter):
    """自动注入 trace 上下文的 Formatter"""

    def format(self, record: logging.LogRecord) -> str:
        record.trace_id = get_trace_id() or "-"
        record.user_id = get_user_id() or "-"
        record.session_id = get_session_id() or "-"
        return super().format(record)


class ColoredFormatter(logging.Formatter):
    """开发环境彩色控制台格式"""

    COLORS = {
        "DEBUG": "\033[36m",     # cyan
        "INFO": "\033[32m",      # green
        "WARNING": "\033[33m",   # yellow
        "ERROR": "\033[31m",     # red
        "CRITICAL": "\033[35m",  # magenta
    }
    RESET = "\033[0m"

    def format(self, record: logging.LogRecord) -> str:
        record.trace_id = get_trace_id() or "-"
        color = self.COLORS.get(record.levelname, self.RESET)
        record.levelname_colored = f"{color}{record.levelname}{self.RESET}"
        return super().format(record)


def _build_formatter(log_format: str) -> logging.Formatter:
    if log_format == "json":
        try:
            from pythonjsonlogger import jsonlogger
            return jsonlogger.JsonFormatter(
                fmt="%(asctime)s %(name)s %(levelname)s %(trace_id)s %(message)s",
                json_ensure_ascii=False,
                timestamp=True,
            )
        except ImportError:
            return TraceFormatter(
                "[%(asctime)s] [%(levelname)s] [%(trace_id)s] %(name)s - %(message)s"
            )
    else:
        return ColoredFormatter(
            "\033[2m%(asctime)s\033[0m [%(levelname_colored)s] \033[1m%(name)s\033[0m | "
            "trace_id=%(trace_id)s | %(message)s"
        )


def setup_logging() -> None:
    """初始化全局日志系统，同时配置控制台 + 按天切割文件"""
    log_level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)
    log_format = getattr(settings, "LOG_FORMAT", "text")

    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)

    # 移除已有 handler，避免重复添加
    root_logger.handlers.clear()

    # 控制台 handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(log_level)
    console_handler.setFormatter(_build_formatter(log_format))
    root_logger.addHandler(console_handler)

    # 文件 handler（按天切割）
    os.makedirs("logs", exist_ok=True)
    file_handler = TimedRotatingFileHandler(
        filename=os.path.join("logs", "app.log"),
        when="midnight",
        interval=1,
        backupCount=30,
        encoding="utf-8",
    )
    file_handler.setLevel(log_level)
    file_handler.setFormatter(
        TraceFormatter(
            "[%(asctime)s] [%(levelname)s] [%(trace_id)s] %(name)s - %(message)s"
        )
    )
    root_logger.addHandler(file_handler)

    # 配置 uvicorn 日志接入同一体系
    for lib in ("uvicorn", "uvicorn.access", "uvicorn.error"):
        lib_logger = logging.getLogger(lib)
        lib_logger.handlers.clear()
        lib_logger.propagate = True


def get_logger(name: str) -> logging.Logger:
    """日志器工厂函数"""
    return logging.getLogger(name)
