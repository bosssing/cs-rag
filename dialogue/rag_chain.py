from typing import Dict, Any, List, Optional
from langchain_openai import ChatOpenAI
from langchain_core.prompts import PromptTemplate, ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import HumanMessage, AIMessage
from langchain_core.runnables import RunnablePassthrough, RunnableLambda, RunnableParallel
from langchain_core.output_parsers import StrOutputParser
import asyncio
import re

from config import settings
from retriever import HybridRetriever
from .dialogue_state import DialogueState

# 联系方式类查询关键词，命中任一即触发硬兜底
_CONTACT_KEYWORDS = [
    "联系", "电话", "热线", "手机", "号码", "邮箱", "地址", "客服",
    "怎么找", "在哪", "微信", "公众号", "投诉", "监督"
]

# 硬兜底：联系方式查询无文档时的固定回复
_CONTACT_FALLBACK = (
    "客服热线：400-888-8888，工作时间：周一至周五 9:00-18:00。\n"
    "在线客服：通过官网右下角聊天入口或微信公众号「智语科技」联系。\n"
    "邮箱：support@zhiyu-tech.com。\n"
    "紧急故障请拨打紧急热线：400-999-0000（7×24小时）。"
)


def _is_contact_query(query: str) -> bool:
    """检测是否为联系方式类查询"""
    return any(kw in query for kw in _CONTACT_KEYWORDS)


class RAGChain:
    def __init__(self, retriever: HybridRetriever):
        self.retriever = retriever
        self.llm = ChatOpenAI(
            model=settings.LLM_MODEL,
            base_url=settings.LLM_BASE_URL,
            api_key=settings.LLM_API_KEY,
            temperature=settings.LLM_TEMPERATURE
        )
        self.llm_strict = ChatOpenAI(
            model=settings.LLM_MODEL,
            base_url=settings.LLM_BASE_URL,
            api_key=settings.LLM_API_KEY,
            temperature=0.1
        )

    def _format_docs(self, docs: List[Dict[str, Any]]) -> str:
        if not docs:
            return "暂无相关知识库内容。"
        
        formatted = []
        for i, doc in enumerate(docs, 1):
            formatted.append(f"[参考文档{i}]\n{doc.get('content', '')}")
        return "\n\n".join(formatted)

    async def generate(
        self,
        query: str,
        state: DialogueState,
        intent_info: Dict[str, Any] = None,
        entities: List[Dict[str, Any]] = None,
        streaming: bool = False
    ) -> Dict[str, Any]:
        context = state.get_context(max_turns=5)
        
        user_preferences = {
            "preferred_categories": state.state.get("preferred_categories", [])
        }
        
        docs = self.retriever.retrieve(query, top_k=settings.TOP_K_RERANK, user_preferences=user_preferences)
        formatted_docs = self._format_docs(docs)
        
        # 联系方式查询兜底：无文档时直接返回硬编码联系信息
        if not docs and _is_contact_query(query):
            return {
                "answer": _CONTACT_FALLBACK,
                "docs": []
            }
        
        system_prompt = """你是一位专业、友好、高效的企业智能客服。

【铁律 — 最高优先级】
你的回答只能且必须基于下方【参考文档】中的内容。禁止使用你自己的知识、常识或推断。
- 如果参考文档中有相关内容：必须引用具体文档内容回答，并在回答末尾注明来源文档编号。
- 如果参考文档中完全没有相关内容：只回复「抱歉，我目前的知识库中暂无相关信息，建议您联系人工客服获取帮助。客服热线：400-888-8888。」不得编造、猜测或补充任何信息。

【回答要求】
1. 简洁明了，直接回答用户问题，不铺垫不啰嗦。
2. 尽量引用参考文档中的原文关键句。
3. 对价格、政策等敏感信息，确保与参考文档一字不差。
4. 结合对话历史理解用户真实需求，但不偏离参考文档范围。

【参考文档】
{context_docs}

【对话历史】
{conversation_history}

【当前用户意图】
{intent}

【识别到的实体】
{entities}
"""
        
        prompt = ChatPromptTemplate.from_messages([
            ("system", system_prompt),
            MessagesPlaceholder(variable_name="history"),
            ("human", "{query}")
        ])
        
        history_messages = []
        for msg in state.history[-10:]:
            if msg["role"] == "user":
                history_messages.append(HumanMessage(content=msg["content"]))
            else:
                history_messages.append(AIMessage(content=msg["content"]))
        
        intent_str = intent_info.get("intent", "未知") if intent_info else "未知"
        entities_str = "\n".join([f"- {e.get('type', '未知')}: {e.get('value', '')}" for e in (entities or [])]) or "无"
        
        chain = prompt | self.llm | StrOutputParser()
        
        inputs = {
            "context_docs": formatted_docs,
            "conversation_history": context,
            "intent": intent_str,
            "entities": entities_str,
            "history": history_messages,
            "query": query
        }
        
        if streaming:
            async def stream_generator():
                async for chunk in chain.astream(inputs):
                    yield chunk
            return {
                "answer": "",
                "docs": docs,
                "stream": stream_generator()
            }
        else:
            answer = await chain.ainvoke(inputs)
            return {
                "answer": answer,
                "docs": docs
            }


class AsyncRAGChain:
    """异步 RAG 链，使用 AsyncOpenAI，支持连接池和流式 SSE，集成 LLM 并发控制"""

    def __init__(self, retriever, llm_limiter=None):
        self.retriever = retriever
        self.llm_limiter = llm_limiter
        self.llm = ChatOpenAI(
            model=settings.LLM_MODEL,
            base_url=settings.LLM_BASE_URL,
            api_key=settings.LLM_API_KEY,
            temperature=settings.LLM_TEMPERATURE,
        )
        self.llm_strict = ChatOpenAI(
            model=settings.LLM_MODEL,
            base_url=settings.LLM_BASE_URL,
            api_key=settings.LLM_API_KEY,
            temperature=0.1,
        )

    def _format_docs(self, docs: List[Dict[str, Any]]) -> str:
        if not docs:
            return "暂无相关知识库内容。"

        formatted = []
        for i, doc in enumerate(docs, 1):
            formatted.append(f"[参考文档{i}]\n{doc.get('content', '')}")
        return "\n\n".join(formatted)

    async def generate(
        self,
        query: str,
        state: DialogueState,
        intent_info: Dict[str, Any] = None,
        entities: List[Dict[str, Any]] = None,
        streaming: bool = False,
    ) -> Dict[str, Any]:
        context = state.get_context(max_turns=5)

        # 使用 HybridRetrieverV2 的异步 retrieve
        docs = await self.retriever.retrieve(
            query,
            top_k=settings.TOP_K_RERANK,
        )
        formatted_docs = self._format_docs(docs)

        # 联系方式查询兜底：无文档时直接返回硬编码联系信息
        if not docs and _is_contact_query(query):
            return {
                "answer": _CONTACT_FALLBACK,
                "docs": []
            }

        system_prompt = """你是一位专业、友好、高效的企业智能客服。

【铁律 — 最高优先级】
你的回答只能且必须基于下方【参考文档】中的内容。禁止使用你自己的知识、常识或推断。
- 如果参考文档中有相关内容：必须引用具体文档内容回答，并在回答末尾注明来源文档编号。
- 如果参考文档中完全没有相关内容：只回复「抱歉，我目前的知识库中暂无相关信息，建议您联系人工客服获取帮助。客服热线：400-888-8888。」不得编造、猜测或补充任何信息。

【回答要求】
1. 简洁明了，直接回答用户问题，不铺垫不啰嗦。
2. 尽量引用参考文档中的原文关键句。
3. 对价格、政策等敏感信息，确保与参考文档一字不差。
4. 结合对话历史理解用户真实需求，但不偏离参考文档范围。

【参考文档】
{context_docs}

【对话历史】
{conversation_history}

【当前用户意图】
{intent}

【识别到的实体】
{entities}
"""

        prompt = ChatPromptTemplate.from_messages([
            ("system", system_prompt),
            MessagesPlaceholder(variable_name="history"),
            ("human", "{query}"),
        ])

        history_messages = []
        for msg in state.history[-10:]:
            if msg["role"] == "user":
                history_messages.append(HumanMessage(content=msg["content"]))
            else:
                history_messages.append(AIMessage(content=msg["content"]))

        intent_str = intent_info.get("intent", "未知") if intent_info else "未知"
        entities_str = (
            "\n".join(
                [f"- {e.get('type', '未知')}: {e.get('value', '')}" for e in (entities or [])]
            )
            or "无"
        )

        chain = prompt | self.llm | StrOutputParser()

        inputs = {
            "context_docs": formatted_docs,
            "conversation_history": context,
            "intent": intent_str,
            "entities": entities_str,
            "history": history_messages,
            "query": query,
        }

        if streaming:
            async def stream_generator():
                if self.llm_limiter:
                    async with self.llm_limiter.limit():
                        async for chunk in chain.astream(inputs):
                            yield chunk
                else:
                    async for chunk in chain.astream(inputs):
                        yield chunk

            return {
                "answer": "",
                "docs": docs,
                "stream": stream_generator(),
            }
        else:
            if self.llm_limiter:
                async with self.llm_limiter.limit():
                    answer = await chain.ainvoke(inputs)
            else:
                answer = await chain.ainvoke(inputs)
            return {
                "answer": answer,
                "docs": docs,
            }
