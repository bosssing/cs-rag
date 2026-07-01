"""
开发环境配置
"""
from .base import BaseConfig


class DevConfig(BaseConfig):
    APP_ENV: str = "dev"
    DEBUG: bool = True
    SECRET_KEY: str = "dev-secret-key-not-for-production"
    LOG_LEVEL: str = "DEBUG"
    LOG_FORMAT: str = "text"
    RATE_LIMIT_PER_MINUTE: int = 10000
    WORKERS: int = 1
