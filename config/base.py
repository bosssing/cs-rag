"""
公共配置基类 — 所有环境共享字段
使用 Pydantic Settings，支持 .env 文件加载
"""
from pydantic_settings import BaseSettings
from typing import Optional


class BaseConfig(BaseSettings):
    # ---- 应用 ----
    APP_NAME: str = "kefu2"
    APP_ENV: str = "dev"
    DEBUG: bool = False
    SECRET_KEY: str = "change-me-in-production"
    API_V1_PREFIX: str = "/api/v1"

    # ---- 服务 ----
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    WORKERS: int = 1

    # ---- LLM ----
    LLM_API_KEY: str = "sk-07ad89fb497a423fa48f77b7116d6ab1"
    LLM_BASE_URL: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    LLM_MODEL: str = "qwen3.6-flash"
    LLM_TEMPERATURE: float = 0.7

    # ---- 嵌入模型 ----
    EMBEDDING_MODEL_NAME: str = "BAAI/bge-large-zh-v1.5"
    EMBEDDING_DEVICE: str = "cpu"

    # ---- Reranker ----
    RERANK_MODEL: str = "BAAI/bge-reranker-base"

    # ---- 向量检索参数 ----
    VECTOR_DIMENSION: int = 1024
    TOP_K_RETRIEVE: int = 10
    TOP_K_RERANK: int = 5
    SEMANTIC_WEIGHT: float = 0.6
    KEYWORD_WEIGHT: float = 0.4
    # 相似度阈值，低于此分数的文档不纳入 LLM 上下文（Reranker 打分，范围约 -5~5）
    RETRIEVAL_SCORE_THRESHOLD: float = -5.0  # 相似度阈值，低于此分数的文档不纳入 LLM 上下文（BGE-Reranker 输出全部为负值）

    # ---- 知识库路径 ----
    KNOWLEDGE_BASE_PATH: str = "data/knowledge_base"
    VECTOR_STORE_PATH: str = "data/vector_store"

    # ---- 数据库 ----
    DATABASE_URL: str = ""
    REDIS_URL: str = ""

    # ---- 向量库 ----
    MILVUS_HOST: str = "127.0.0.1"
    MILVUS_PORT: int = 19530

    # ---- 限流 ----
    RATE_LIMIT_PER_MINUTE: int = 1000

    # ---- 日志 ----
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "text"

    # ---- 合规 ----
    COMPLIANCE_API_KEY: str = ""
    SENSITIVE_WORDS_PATH: str = "data/sensitive_words.txt"

    # ---- 状态后端 ----
    STATE_BACKEND: str = "redis"  # redis / memory

    # ---- JWT ----
    JWT_SECRET_KEY: str = "kefu2-jwt-secret-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 60

    model_config = {
        "env_file": ".env",
        "extra": "allow",
    }
