"""
预发布环境配置
"""
from .base import BaseConfig


class StagingConfig(BaseConfig):
    APP_ENV: str = "staging"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"
    RATE_LIMIT_PER_MINUTE: int = 5000
    WORKERS: int = 2
