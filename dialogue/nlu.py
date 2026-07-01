from typing import Dict, Any, List
from langchain_openai import ChatOpenAI
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field
import hashlib
import json

from config import settings
from dialogue.nlu_ner import LocalNER


class IntentClassification(BaseModel):
    intent: str = Field(description="用户意图分类")
    confidence: float = Field(description="意图置信度")
    explanation: str = Field(description="意图分类的解释")


class EntityExtraction(BaseModel):
    entities: List[Dict[str, Any]] = Field(description="抽取到的实体列表")


class NLU:
    def __init__(self):
        self.llm = ChatOpenAI(
            model=settings.LLM_MODEL,
            base_url=settings.LLM_BASE_URL,
            api_key=settings.LLM_API_KEY,
            temperature=0.1
        )
        
        self.intents = [
            "咨询类",
            "投诉类",
            "建议类",
            "业务办理",
            "信息查询",
            "售后问题",
            "产品咨询",
            "价格咨询",
            "其他"
        ]

    async def classify_intent(self, query: str) -> Dict[str, Any]:
        prompt = PromptTemplate(
            template="""你是一个企业智能客服系统的意图识别专家。请根据用户输入准确识别意图。

【背景】这是一家智能客服 SaaS 公司，产品包括 AI 对话机器人、知识库管理、数据分析平台等。

【意图定义与示例】
- 产品咨询：询问产品功能/能力/特性。例："你们的系统支持多语言吗？"、"这个能不能对接企业微信？"
- 价格咨询：询问价格/费用/套餐。例："基础版多少钱？"、"有没有免费试用？"
- 售后问题：涉及退换/保修/技术支持。例："买了之后怎么部署？"、"出 bug 了怎么办？"
- 业务办理：购买/开通/续费/升级。例："我要升级到专业版"、"帮我把服务续费一年"
- 投诉类：表达不满/投诉/索赔。例："你们的服务太差了"、"我要投诉"
- 建议类：提建议/改进意见。例："希望增加钉钉对接"、"能不能做个手机版"
- 信息查询：查询账号/订单/合同等信息。例："我的订单到哪了？"、"账号有效期到什么时候？"
- 咨询类：一般性咨询/询问，不属于以上任何具体类别时用此分类。例："你们是做什么的？"、"在吗？"
- 其他：闲聊/寒暄/无法归类。例："你好"、"谢谢"、"今天天气不错"

用户输入: {query}

{format_instructions}

请只从以上 9 个类别中选择，不要创造新类别。""",
            input_variables=["query"],
            partial_variables={
                "format_instructions": PydanticOutputParser(pydantic_object=IntentClassification).get_format_instructions()
            }
        )
        
        chain = prompt | self.llm
        
        try:
            result = await chain.ainvoke({"query": query})
            
            parser = PydanticOutputParser(pydantic_object=IntentClassification)
            parsed = parser.parse(result.content)
            return parsed.dict()
        except Exception as e:
            return {
                "intent": "咨询类",
                "confidence": 0.5,
                "explanation": f"默认分类，解析错误: {str(e)}"
            }

    async def extract_entities(self, query: str) -> Dict[str, Any]:
        prompt = PromptTemplate(
            template="""你是一个实体抽取专家。请从用户输入中抽取关键实体。

用户输入: {query}

请抽取以下类型的实体（如果存在）:
- 产品名称
- 订单号
- 日期
- 金额
- 联系方式
- 其他业务相关实体

返回JSON格式，每个实体包含: name(实体名), value(实体值), type(实体类型)

{format_instructions}
""",
            input_variables=["query"],
            partial_variables={
                "format_instructions": PydanticOutputParser(pydantic_object=EntityExtraction).get_format_instructions()
            }
        )
        
        chain = prompt | self.llm
        
        try:
            result = await chain.ainvoke({"query": query})
            parser = PydanticOutputParser(pydantic_object=EntityExtraction)
            parsed = parser.parse(result.content)
            return parsed.dict()
        except Exception as e:
            return {"entities": []}

    async def parse(self, query: str) -> Dict[str, Any]:
        intent_result = await self.classify_intent(query)
        entity_result = await self.extract_entities(query)
        
        return {
            "query": query,
            "intent": intent_result,
            "entities": entity_result["entities"]
        }


class NLUWithCache:
    """带 Redis 缓存的 NLU 意图识别，集成 LocalNER 离线实体抽取"""

    # 常见实体类型：如果 LocalNER 已覆盖，则跳过 LLM 实体抽取
    COVERED_ENTITY_TYPES = {"email", "phone", "order_id", "date", "amount", "url"}

    def __init__(self):
        self.nlu = NLU()
        self.local_ner = LocalNER()

    def _cache_key(self, query: str) -> str:
        h = hashlib.sha256(query.encode("utf-8")).hexdigest()
        return f"nlu:intent:{h}"

    async def parse(self, query: str) -> Dict[str, Any]:
        # 先用 LocalNER 抽取实体
        local_entities = self.local_ner.extract(query)

        try:
            from core.redis_client import get_redis
            redis = get_redis()
            await redis.connect()

            cached = await redis._client.get(self._cache_key(query))
            if cached:
                cached_result = json.loads(cached)
                merged = self._merge_entities(cached_result, local_entities)
                return merged

            result = await self.nlu.parse(query)
            merged = self._merge_entities(result, local_entities)

            # 缓存意图结果，TTL 60 秒
            await redis._client.setex(
                self._cache_key(query), 60, json.dumps(merged, ensure_ascii=False)
            )
            return merged

        except Exception:
            # Redis 不可用时降级为直接 NLU 调用
            result = await self.nlu.parse(query)
            return self._merge_entities(result, local_entities)

    def _merge_entities(
        self,
        nlu_result: Dict[str, Any],
        local_entities: Dict[str, List[str]],
    ) -> Dict[str, Any]:
        """合并 LocalNER 实体与 LLM 实体抽取结果。"""
        if not local_entities:
            return nlu_result

        llm_entities = nlu_result.get("entities", [])
        if not isinstance(llm_entities, list):
            llm_entities = []

        llm_values = {e.get("value", "") for e in llm_entities if isinstance(e, dict)}

        for entity_type, values in local_entities.items():
            for v in values:
                if v not in llm_values:
                    llm_entities.append({
                        "name": entity_type,
                        "value": v,
                        "type": entity_type,
                        "source": "local_ner",
                    })

        result = dict(nlu_result)
        result["entities"] = llm_entities
        return result
