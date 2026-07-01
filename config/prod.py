"""
生产环境配置
"""
from .base import BaseConfig


class ProdConfig(BaseConfig):
    APP_ENV: str = "prod"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"
    RATE_LIMIT_PER_MINUTE: int = 60
    WORKERS: int = 4
