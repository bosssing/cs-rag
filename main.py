import os
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'

from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import uvicorn
import logging
from datetime import datetime
import os
import uuid

from config import settings
from core.logging import setup_logging, get_logger
from core.middleware import TraceMiddleware, ExceptionHandlerMiddleware
from core.response import success_response, error_response
from core.tenant import TenantMiddleware
from core.llm_limiter import LLMConcurrencyLimiter
from core.pool_config import PoolConfig
from dialogue.context_manager import ContextManager
from dialogue.compliance_v2 import ComplianceEngineV2
from retriever import VectorStore, HybridRetriever, Reranker
from retriever.hybrid_retriever import HybridRetrieverV2
from dialogue import NLU, DialogueStateManager, RAGChain, ComplianceChecker
from dialogue.nlu import NLUWithCache
from dialogue.dialogue_state import get_state_manager
from dialogue.rag_chain import AsyncRAGChain

setup_logging()
logger = get_logger(__name__)

vector_store = None
reranker = None
hybrid_retriever = None
hybrid_retriever_v2 = None
nlu = None
nlu_cache = None
state_manager = None
rag_chain = None
rag_chain_v2 = None
compliance_checker = None
compliance_v2 = None
context_manager = None
llm_limiter = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global vector_store, reranker, hybrid_retriever, hybrid_retriever_v2
    global qdrant_store, nlu, nlu_cache, state_manager, rag_chain, rag_chain_v2
    global compliance_checker, compliance_v2, context_manager, llm_limiter

    logger.info("正在初始化系统组件...")

    # 1) 传统检索组件（FAISS + BGE）
    vector_store = VectorStore()
    if not vector_store.load():
        doc_count = vector_store.load_knowledge_base()
        if doc_count == 0:
            logger.warning("知识库为空，正在创建示例知识库...")
            create_sample_knowledge_base()
            vector_store.load_knowledge_base()
        vector_store.save()

    reranker = Reranker()
    hybrid_retriever = HybridRetriever(vector_store, reranker)

    # 2) V2 检索组件（FAISS + 倒排索引）
    hybrid_retriever_v2 = HybridRetrieverV2(vector_store, reranker)

    # 6) NLU
    nlu = NLU()
    nlu_cache = NLUWithCache()

    # 7) 状态管理器（按配置切换 redis/memory）
    state_manager = get_state_manager()

    # 4) RAG 链
    rag_chain = RAGChain(hybrid_retriever)
    rag_chain_v2 = AsyncRAGChain(hybrid_retriever_v2, llm_limiter=llm_limiter)

    # 9) 合规检查（V1）
    compliance_checker = ComplianceChecker()

    # 10) LLM 并发控制器
    llm_limiter = LLMConcurrencyLimiter(max_concurrent=PoolConfig.LLM_MAX_CONCURRENT)
    logger.info(f"LLM 并发控制器已初始化 (max_concurrent={PoolConfig.LLM_MAX_CONCURRENT})")

    # 11) 合规引擎 V2
    compliance_v2 = ComplianceEngineV2(
        sensitive_words_path=getattr(settings, 'SENSITIVE_WORDS_PATH', None),
    )
    logger.info("合规引擎 V2 已初始化")

    # 12) 上下文管理器
    context_manager = ContextManager(
        max_tokens=getattr(settings, 'CONTEXT_MAX_TOKENS', 4096),
        reserve_tokens=getattr(settings, 'CONTEXT_RESERVE_TOKENS', 1024),
    )
    logger.info("上下文管理器已初始化")

    logger.info("系统初始化完成！")
    yield
    logger.info("正在关闭系统组件...")
    try:
        from core.redis_client import get_redis
        await get_redis().close()
    except Exception:
        pass


app = FastAPI(
    title="企业级智能客服RAG问答系统",
    version="2.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 自定义中间件
app.add_middleware(TraceMiddleware)
app.add_middleware(TenantMiddleware)
app.add_middleware(ExceptionHandlerMiddleware)

# 限流中间件（依赖未安装时注释）
# try:
#     from slowapi import Limiter, _rate_limit_exceeded_handler
#     from slowapi.util import get_remote_address
#     from slowapi.errors import RateLimitExceeded
#     limiter = Limiter(key_func=get_remote_address)
#     app.state.limiter = limiter
#     app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
# except ImportError:
#     pass


def create_sample_knowledge_base():
    sample_data = [
        {
            "id": "1",
            "title": "产品介绍",
            "content": "我们公司主要提供智能客服解决方案，包括AI对话机器人、知识库管理系统、数据分析平台等产品。",
            "category": "产品介绍",
            "created_at": datetime.now().isoformat()
        },
        {
            "id": "2",
            "title": "价格说明",
            "content": "我们的产品价格根据企业规模和需求定制，基础版每月999元起，专业版每月2999元起，企业版请咨询销售。",
            "category": "价格咨询",
            "created_at": datetime.now().isoformat()
        },
        {
            "id": "3",
            "title": "售后服务政策",
            "content": "我们提供7×24小时技术支持服务。产品购买后有30天无理由退款保证，1年免费维保服务。",
            "category": "售后服务",
            "created_at": datetime.now().isoformat()
        },
        {
            "id": "4",
            "title": "联系方式",
            "content": "客服热线：400-888-8888，工作时间：周一至周五 9:00-18:00。邮箱：support@example.com。",
            "category": "联系方式",
            "created_at": datetime.now().isoformat()
        },
        {
            "id": "5",
            "title": "产品功能说明",
            "content": "智能客服系统支持多轮对话、意图识别、实体抽取、知识库管理、数据分析、API对接等功能。",
            "category": "产品功能",
            "created_at": datetime.now().isoformat()
        }
    ]

    os.makedirs(settings.KNOWLEDGE_BASE_PATH, exist_ok=True)
    import json
    with open(os.path.join(settings.KNOWLEDGE_BASE_PATH, "sample.json"), "w", encoding="utf-8") as f:
        json.dump(sample_data, f, ensure_ascii=False, indent=2)


# ==================== 请求模型 ====================

class ChatRequest(BaseModel):
    query: str
    session_id: Optional[str] = None
    streaming: Optional[bool] = False


class ChatResponse(BaseModel):
    answer: str
    session_id: str
    intent: Optional[Dict[str, Any]] = None
    entities: Optional[List[Dict[str, Any]]] = None
    docs: Optional[List[Dict[str, Any]]] = None


class LoginRequest(BaseModel):
    username: str
    password: str


class RegisterRequest(BaseModel):
    username: str
    email: str
    password: str


# ==================== 根路由 ====================

@app.get("/")
async def root():
    return FileResponse("static/index.html")


# ==================== 健康检查 ====================

@app.get("/health/live")
async def health_live():
    return {"status": "alive", "timestamp": datetime.now().isoformat()}


@app.get("/health/ready")
async def health_ready():
    components = {
        "vector_store": vector_store is not None and len(vector_store.documents) > 0,
        "reranker": reranker is not None,
        "nlu": nlu is not None,
        "state_manager": state_manager is not None,
        "rag_chain": rag_chain is not None,
    }
    all_ready = all(components.values())
    return {
        "status": "ready" if all_ready else "not_ready",
        "components": components,
    }


@app.get("/health/metrics")
async def health_metrics():
    return {
        "vector_store_documents": len(vector_store.documents) if vector_store else 0,
        "active_sessions": len(state_manager.sessions) if state_manager else 0,
    }


# ==================== API v1 路由 ====================

@app.post("/api/v1/auth/login")
async def login(req: LoginRequest):
    try:
        import jwt
        from datetime import timedelta

        # 简单验证（生产环境需查数据库）
        if req.username != "admin" or req.password != "admin123":
            raise HTTPException(status_code=401, detail="用户名或密码错误")

        payload = {
            "sub": req.username,
            "iat": datetime.utcnow(),
            "exp": datetime.utcnow() + timedelta(minutes=settings.JWT_EXPIRE_MINUTES),
        }
        token = jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
        return success_response(
            data={"access_token": token, "token_type": "bearer"},
            message="登录成功",
        )
    except HTTPException:
        raise
    except ImportError:
        return success_response(
            data={"access_token": "mock-token", "token_type": "bearer"},
            message="登录成功（JWT 库未安装，返回 mock token）",
        )


@app.post("/api/v1/auth/register")
async def register(req: RegisterRequest):
    return success_response(
        data={"username": req.username, "email": req.email},
        message="注册成功（演示模式，未实际写入数据库）",
    )


@app.post("/api/v1/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    try:
        # ---- 合规检查：用户输入 ----
        if compliance_v2:
            input_check = await compliance_v2.check_input(request.query)
            if not input_check["passed"]:
                return ChatResponse(
                    answer="抱歉，您的消息包含不符合规定的内容，无法处理。",
                    session_id=request.session_id or "",
                )

        session_id = request.session_id or state_manager.create_session()
        state = state_manager.get_or_create_session(session_id)

        nlu_result = await nlu_cache.parse(request.query)

        state.add_message("user", request.query, {
            "intent": nlu_result["intent"],
            "entities": nlu_result["entities"]
        })

        # ---- 上下文窗口管理 ----
        if context_manager:
            history_msgs = state.get_messages_list()
            trimmed = context_manager.build_context(
                system_prompt="你是一位专业的企业智能客服。",
                history=history_msgs,
                user_query=request.query,
            )
            # 仅保留最后一条 user 消息之后的有效历史
            logger.debug(f"上下文窗口: {len(history_msgs)}条 → {len(trimmed)}条")

        rag_result = await rag_chain.generate(
            query=request.query,
            state=state,
            intent_info=nlu_result["intent"],
            entities=nlu_result["entities"],
            streaming=request.streaming
        )

        # ---- 合规检查：LLM 输出 ----
        compliance_result = await compliance_checker.check_and_correct(
            rag_result["answer"],
            request.query
        )

        final_answer = compliance_result["corrected_answer"]

        # ---- V2 输出合规复核 ----
        if compliance_v2:
            output_check = await compliance_v2.check_output(final_answer)
            if not output_check["passed"]:
                final_answer = "抱歉，系统暂时无法生成合适的回复，请稍后重试。"

        state.add_message("assistant", final_answer, {
            "docs": rag_result.get("docs", []),
            "compliance": compliance_result
        })

        return ChatResponse(
            answer=final_answer,
            session_id=session_id,
            intent=nlu_result["intent"],
            entities=nlu_result["entities"],
            docs=rag_result.get("docs", [])
        )

    except Exception as e:
        logger.error(f"对话处理错误: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/chat/stream")
async def chat_stream(request: ChatRequest):
    async def generate():
        try:
            session_id = request.session_id or state_manager.create_session()
            state = state_manager.get_or_create_session(session_id)

            nlu_result = await nlu_cache.parse(request.query)
            state.add_message("user", request.query)

            rag_result = await rag_chain.generate(
                query=request.query,
                state=state,
                intent_info=nlu_result["intent"],
                entities=nlu_result["entities"],
                streaming=True
            )

            full_answer = ""
            async for chunk in rag_result["stream"]:
                full_answer += chunk
                yield f"data: {chunk}\n\n"

            compliance_result = await compliance_checker.check_and_correct(full_answer, request.query)
            state.add_message("assistant", compliance_result["corrected_answer"])

        except Exception as e:
            logger.error(f"流式对话错误: {e}", exc_info=True)
            yield f"data: 抱歉，发生了错误: {str(e)}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")


@app.get("/api/v1/sessions")
async def list_sessions():
    sessions = state_manager.get_all_sessions()
    return success_response(data={
        "sessions": [
            {
                "session_id": s["session_id"],
                "created_at": s["created_at"],
                "updated_at": s["updated_at"],
                "history_count": len(s["history"])
            }
            for s in sessions
        ]
    })


@app.get("/api/v1/sessions/{session_id}")
async def get_session(session_id: str):
    session = state_manager.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")
    return success_response(data=session.to_dict())


@app.get("/api/v1/sessions/{session_id}/messages")
async def get_session_messages(session_id: str):
    session = state_manager.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")
    return success_response(data={
        "session_id": session_id,
        "messages": [
            {
                "role": msg.get("role", "assistant"),
                "content": msg.get("content", ""),
                "created_at": msg.get("timestamp", ""),
            }
            for msg in session.history
        ]
    })


@app.delete("/api/v1/sessions/{session_id}")
async def delete_session(session_id: str):
    success = state_manager.delete_session(session_id)
    if not success:
        raise HTTPException(status_code=404, detail="会话不存在")
    return success_response(message="会话已删除")


@app.post("/api/v1/sessions/{session_id}/clear")
async def clear_session(session_id: str):
    session = state_manager.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")
    session.history.clear()
    session.state.clear()
    session.entities.clear()
    session.intent_history.clear()
    return success_response(message="会话已清空")


# ==================== 管理后台 ====================

@app.get("/api/v1/admin/stats")
async def admin_stats():
    """管理后台统计入口（基础 JSON 占位）。"""
    return success_response(data={
        "total_sessions": len(state_manager.sessions) if state_manager else 0,
        "vector_store_documents": len(vector_store.documents) if vector_store else 0,
        "llm_concurrent_capacity": llm_limiter.max_concurrent if llm_limiter else 0,
        "timestamp": datetime.now().isoformat(),
    })


# ==================== 知识库管理 CRUD 占位 ====================

@app.get("/api/v1/knowledge")
async def list_knowledge():
    """知识库列表（占位）。"""
    if vector_store:
        docs = [
            {"id": d.get("id", ""), "title": d.get("title", ""), "category": d.get("category", "")}
            for d in vector_store.documents[:20]
        ]
    else:
        docs = []
    return success_response(data={"documents": docs, "total": len(docs)})


@app.post("/api/v1/knowledge")
async def create_knowledge(doc: dict):
    """创建知识库条目（占位）。"""
    return success_response(
        data={"id": str(uuid.uuid4()), "title": doc.get("title", ""), "status": "created"},
        message="知识条目已创建（占位，未持久化）",
    )


@app.put("/api/v1/knowledge/{doc_id}")
async def update_knowledge(doc_id: str, doc: dict):
    """更新知识库条目（占位）。"""
    return success_response(
        data={"id": doc_id, "title": doc.get("title", ""), "status": "updated"},
        message=f"知识条目 {doc_id} 已更新（占位）",
    )


@app.delete("/api/v1/knowledge/{doc_id}")
async def delete_knowledge(doc_id: str):
    """删除知识库条目（占位）。"""
    return success_response(message=f"知识条目 {doc_id} 已删除（占位）")


# ==================== 旧版兼容路由（无 v1 前缀） ====================

@app.post("/api/chat")
async def chat_legacy(request: ChatRequest):
    return await chat(request)


@app.post("/api/chat/stream")
async def chat_stream_legacy(request: ChatRequest):
    return await chat_stream(request)


@app.get("/api/sessions")
async def list_sessions_legacy():
    return await list_sessions()


@app.get("/api/sessions/{session_id}")
async def get_session_legacy(session_id: str):
    return await get_session(session_id)


@app.delete("/api/sessions/{session_id}")
async def delete_session_legacy(session_id: str):
    return await delete_session(session_id)


@app.post("/api/sessions/{session_id}/clear")
async def clear_session_legacy(session_id: str):
    return await clear_session(session_id)


if __name__ == "__main__":
    app.mount("/static", StaticFiles(directory="static"), name="static")
    uvicorn.run(app, host=settings.HOST, port=settings.PORT)
