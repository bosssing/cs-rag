# 企业级智能客服 RAG 问答系统

> 基于 LangChain + FastAPI + FAISS + BGE 的企业级智能客服系统，支持多轮对话、知识库检索、合规审核与多环境部署。

## 目录

- [项目简介](#项目简介)
- [核心功能](#核心功能)
- [技术栈](#技术栈)
- [项目结构](#项目结构)
- [环境要求](#环境要求)
- [快速开始](#快速开始)
- [配置说明](#配置说明)
- [Docker 部署](#docker-部署)
- [API 接口](#api-接口)
- [知识库配置](#知识库配置)
- [许可证](#许可证)

---

## 项目简介

本项目是一个完整的企业级智能客服 RAG（检索增强生成）问答系统，通过结合大语言模型（LLM）与本地知识库检索，实现高准确率的自动问答服务。系统支持多轮对话状态管理、语义检索、重排优化、合规内容审核等企业级特性。

**当前版本**：v2.0.0

---

## 核心功能

### 1. 对话引擎

- **NLU 语义解析**：意图识别 + 实体抽取（NLUWithCache 支持 Redis 缓存）
- **多轮对话状态管理**：`DialogueStateManager` 追踪上下文与对话状态
- **RAG 检索增强生成**：`AsyncRAGChain` 支持流式/非流式输出
- **合规审核引擎**：V1（`ComplianceChecker`）+ V2（`ComplianceEngineV2`）双层审核，覆盖输入/输出双向校验

### 2. 检索系统

- **向量编码**：`Sentence-BERT`（BGE-large-zh）中文语义向量
- **向量索引**：FAISS 高性能向量检索
- **混合检索**：语义检索 + 关键词检索加权融合
- **重排模型**：BGE Reranker 对候选文档二次精排
- **Qdrant 支持**：可选接入 Qdrant 向量数据库（`qdrant_store.py`）

### 3. 工程化能力

- **多环境配置**：`config/` 目录支持 dev / staging / prod 环境切换（基于 `pydantic-settings`）
- **数据库持久化**：SQLAlchemy（asyncpg）+ PostgreSQL，支持会话、消息、用户、审计日志存储
- **Redis 缓存**：支持会话状态后端切换（Redis / 内存），NLU 结果缓存
- **LLM 并发控制**：`LLMConcurrencyLimiter` 限制 LLM 并发请求数
- **请求追踪**：`TraceMiddleware` 为每个请求注入 `X-Trace-Id`
- **全局异常处理**：标准化 JSON 错误响应
- **Alembic 迁移**：数据库 Schema 版本管理
- **Gunicorn 生产部署**：`gunicorn.conf.py` 预配置多 worker

---

## 技术栈

| 层级 | 技术选型 |
|------|----------|
| **后端框架** | FastAPI（ASGI）+ Uvicorn / Gunicorn |
| **LLM 框架** | LangChain + langchain-openai |
| **向量检索** | FAISS + Sentence-Transformers（BGE） |
| **重排模型** | FlagEmbedding（BGE Reranker） |
| **向量数据库（可选）** | Qdrant |
| **大语言模型** | 阿里云通义千问（DashScope API 兼容模式） |
| **关系型数据库** | PostgreSQL（pgvector 扩展支持） |
| **缓存 / 状态** | Redis（hiredis） |
| **ORM** | SQLAlchemy 2.0（异步） |
| **数据库迁移** | Alembic |
| **前端** | 原生 HTML + CSS + JavaScript（静态文件） |
| **容器化** | Docker + docker-compose |
| **认证** | JWT（python-jose） |
| **限流** | slowapi（可选，依赖未安装时自动降级） |

---

## 项目结构

```
kefu2/
├── config.py                  # 兼容包装（从 config/ 导入）
├── main.py                    # FastAPI 主程序（lifespan 初始化所有组件）
├── serve_frontend.py          # 独立前端服务（可选）
├── requirements.txt           # Python 依赖清单
├── gunicorn.conf.py           # Gunicorn 生产部署配置
├── docker-compose.yml         # Docker 服务定义（PostgreSQL + Redis）
├── alembic.ini                # Alembic 配置文件
├── start.bat / start.sh       # 一键启动脚本（Windows / Linux）
│
├── config/                    # 多环境配置
│   ├── __init__.py            # 自动加载（根据 APP_ENV 环境变量）
│   ├── base.py                # 公共配置基类
│   ├── dev.py                 # 开发环境配置
│   ├── staging.py             # 预发环境配置
│   └── prod.py                # 生产环境配置
│
├── core/                      # 核心基础设施
│   ├── context.py             # 请求上下文（trace_id / user_id / session_id）
│   ├── logging.py             # 日志初始化（JSON / 文本格式）
│   ├── middleware.py          # TraceMiddleware + ExceptionHandlerMiddleware
│   ├── tenant.py              # 多租户中间件（TenantMiddleware）
│   ├── llm_limiter.py         # LLM 并发控制器
│   ├── pool_config.py         # 连接池配置
│   ├── redis_client.py        # Redis 异步客户端封装
│   └── response.py            # 标准化响应工具（success_response / error_response）
│
├── dialogue/                   # 对话核心模块
│   ├── nlu.py                 # NLU 语义理解（意图 + 实体）
│   ├── nlu_ner.py             # 命名实体识别（NER）
│   ├── dialogue_state.py      # 对话状态管理器
│   ├── rag_chain.py           # RAG 链（V1 同步 / V2 异步）
│   ├── compliance.py          # 合规检查器 V1
│   ├── compliance_v2.py       # 合规引擎 V2（支持敏感词文件）
│   └── context_manager.py     # 上下文窗口管理（token 预算控制）
│
├── retriever/                  # 检索模块
│   ├── vector_store.py        # FAISS 向量存储（增删改查 + 持久化）
│   ├── hybrid_retriever.py    # 混合检索器（语义 + 关键词）
│   ├── reranker.py            # BGE Reranker 重排封装
│   ├── qdrant_store.py        # Qdrant 向量数据库接口
│   └── qdrant_store_test.py  # Qdrant 测试脚本
│
├── models/                    # 数据库 ORM 模型
│   ├── base.py                # Base + async_engine + get_db
│   ├── user.py                # 用户表
│   ├── session.py             # 会话表
│   ├── message.py             # 消息表
│   ├── document.py            # 知识库文档表
│   ├── audit.py               # 审计日志表
│   └── .lock                  # 模型下载锁文件
│
├── static/                    # 前端静态文件
│   ├── index.html             # 主页面
│   ├── style.css              # 样式
│   └── app.js                 # 前端交互逻辑
│
├── data/                      # 数据与知识库
│   ├── knowledge_base/         # 知识库 JSON 文件（自动加载）
│   │   └── sample.json        # 示例知识库
│   ├── vector_store/           # FAISS 索引 + 元数据持久化
│   │   ├── index.faiss
│   │   └── metadata.pkl
│   ├── check_faiss.py         # FAISS 索引检查工具
│   ├── check_kb.py            # 知识库检查工具
│   ├── rebuild_kb.py          # 重建知识库脚本
│   ├── debug_retrieve.py      # 检索调试工具
│   └── debug_rerank.py        # 重排调试工具
│
├── logs/                      # 日志目录
│   └── .gitkeep
│
├── migrations/                 # Alembic 迁移脚本目录
│   └── __init__.py
│
├── alembic/                   # Alembic 迁移配置
│   ├── env.py                 # 环境脚本
│   ├── script.py.mako         # 迁移模板
│   └── versions/              # 版本文件
│       └── c760358b9da9_init_all_tables.py
│
└── models/                    # 本地模型缓存（BGE Reranker 等）
    └── BAAI/bge-reranker-base/
```

---

## 环境要求

- **Python**：3.11+
- **PostgreSQL**：16+（需 pgvector 扩展，或使用 `pgvector/pgvector:pg16` Docker 镜像）
- **Redis**：7+（可选，生产环境推荐）

---

## 快速开始

### 方式一：一键启动

**Windows**：

```bash
start.bat
```

**Linux / macOS**：

```bash
chmod +x start.sh
./start.sh
```

### 方式二：手动启动

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置环境变量（可选）
# 编辑 .env 填写 DATABASE_URL、REDIS_URL、LLM_API_KEY 等
# 不配置则以 dev 默认值运行

# 3. 启动服务（开发模式）
python main.py

# 生产模式（Gunicorn）
gunicorn -c gunicorn.conf.py main:app
```

服务启动后访问：**http://localhost:8000**

---

## 配置说明

配置文件位于 `config/` 目录，通过环境变量 `APP_ENV` 切换环境：

| `APP_ENV` | 加载配置 | 说明 |
|-----------|---------|------|
| `dev`（默认） | `config/dev.py` | 开发环境 |
| `staging` | `config/staging.py` | 预发环境 |
| `prod` | `config/prod.py` | 生产环境 |

### 关键配置项（`config/base.py`）

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `LLM_MODEL` | `qwen3.6-flash` | 大模型名称 |
| `LLM_BASE_URL` | DashScope 兼容端点 | LLM API 地址 |
| `EMBEDDING_MODEL_NAME` | `BAAI/bge-large-zh-v1.5` | 嵌入模型 |
| `RERANK_MODEL` | `BAAI/bge-reranker-base` | 重排模型 |
| `TOP_K_RETRIEVE` | `10` | 召回候选数 |
| `TOP_K_RERANK` | `5` | 重排后保留数 |
| `STATE_BACKEND` | `redis` | 会话状态后端（`redis`/`memory`） |
| `DATABASE_URL` | 空 | PostgreSQL 连接串 |
| `REDIS_URL` | 空 | Redis 连接串 |

> ⚠️ **生产环境务必修改** `SECRET_KEY`、`JWT_SECRET_KEY`、`LLM_API_KEY`，并正确配置 `DATABASE_URL` 与 `REDIS_URL`。

---

## Docker 部署

使用 `docker-compose.yml` 快速启动 PostgreSQL + Redis：

```bash
docker-compose up -d
docker-compose ps
docker-compose down   # 停止
```

| 服务 | 端口 | 用户 | 密码 | 数据库 |
|------|------|------|------|--------|
| PostgreSQL | 5432 | `kefu2` | `kefu2_secret_2024` | `kefu2` |
| Redis | 6379 | — | `kefu2_redis_2024` | — |

---

## API 接口

### 认证

```
POST /api/v1/auth/login
Body: { "username": "admin", "password": "admin123" }
```

### 对话

```
POST /api/v1/chat          # 非流式对话
POST /api/v1/chat/stream   # SSE 流式对话
Body: { "query": "问题", "session_id": "可选", "streaming": false }
```

### 会话管理

```
GET    /api/v1/sessions                    # 所有会话
GET    /api/v1/sessions/{sid}              # 会话详情
GET    /api/v1/sessions/{sid}/messages     # 消息列表
DELETE /api/v1/sessions/{sid}              # 删除会话
POST   /api/v1/sessions/{sid}/clear        # 清空历史
```

### 健康检查

```
GET /health/live      # 存活
GET /health/ready     # 就绪
GET /health/metrics   # 指标
```

### 知识库（占位）

```
GET    /api/v1/knowledge      # 列表
POST   /api/v1/knowledge      # 创建
PUT    /api/v1/knowledge/{id} # 更新
DELETE /api/v1/knowledge/{id} # 删除
```

---

## 知识库配置

知识库 JSON 文件放在 `data/knowledge_base/` 目录，启动时自动加载。

```json
[
  {
    "id": "1",
    "title": "产品介绍",
    "content": "我们公司主要提供智能客服解决方案...",
    "category": "产品介绍",
    "created_at": "2024-01-01T00:00:00"
  }
]
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `id` | string | 是 | 唯一标识 |
| `title` | string | 是 | 标题 |
| `content` | string | 是 | 正文 |
| `category` | string | 否 | 分类 |
| `created_at` | string | 否 | 时间 |

---

## 许可证

MIT License

*Last updated: 2026-07-01*
