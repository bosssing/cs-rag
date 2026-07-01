"""
配置自动加载器 — 根据 APP_ENV 环境变量选择对应配置
默认 dev
"""
import os
from .base import BaseConfig
from .dev import DevConfig
from .staging import StagingConfig
from .prod import ProdConfig


ENV_CONFIG_MAP = {
    "dev": DevConfig,
    "staging": StagingConfig,
    "prod": ProdConfig,
    "development": DevConfig,
    "production": ProdConfig,
}


def get_config() -> BaseConfig:
    env = os.getenv("APP_ENV", "dev").lower()
    config_cls = ENV_CONFIG_MAP.get(env, DevConfig)
    return config_cls()


# 模块加载时即解析配置，保证单例
settings = get_config()
