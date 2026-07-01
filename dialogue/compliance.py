from typing import Dict, Any, Tuple
from langchain_openai import ChatOpenAI
from langchain_core.prompts import PromptTemplate

from config import settings


class ComplianceChecker:
    def __init__(self):
        self.llm = ChatOpenAI(
            model=settings.LLM_MODEL,
            base_url=settings.LLM_BASE_URL,
            api_key=settings.LLM_API_KEY,
            temperature=0.0
        )
        
        self.sensitive_keywords = [
            "退款", "退货", "投诉", "赔偿", "诉讼", "法律",
            "违规", "违法", "诈骗", "泄露", "隐私", "保密",
            "价格", "费用", "优惠", "折扣", "活动",
            "领导", "上级", "管理", "负责人"
        ]
        
        self.safe_responses = {
            "退款": "关于退款问题，我们有完善的退款政策。您可以在订单详情页申请退款，或联系我们的人工客服为您处理。",
            "退货": "如需退货，请先在订单详情页提交退货申请，我们会尽快为您处理。如有疑问，可联系人工客服。",
            "投诉": "非常抱歉给您带来不好的体验。我们非常重视您的反馈，请您详细描述问题，我们会认真处理。",
            "default": "感谢您的咨询。为了给您提供更准确的服务，建议您联系我们的人工客服，我们会有专业人员为您处理。"
        }

    def check_keywords(self, text: str) -> Tuple[bool, list]:
        found_keywords = []
        for keyword in self.sensitive_keywords:
            if keyword in text:
                found_keywords.append(keyword)
        return len(found_keywords) > 0, found_keywords

    async def check_compliance_llm(self, answer: str) -> Dict[str, Any]:
        prompt = PromptTemplate(
            template="""你是一个内容合规性检查专家。请检查以下客服回答是否符合业务规范。

【回答内容】
{answer}

【检查标准】
1. 是否包含虚假信息或夸大宣传
2. 是否泄露企业机密或用户隐私
3. 是否使用了不恰当的语言
4. 是否违反了相关法律法规
5. 是否做出了无法兑现的承诺

请按以下格式返回JSON:
{{
    "is_compliant": true/false,
    "issues": ["问题1", "问题2"],
    "suggestion": "修改建议"
}}
""",
            input_variables=["answer"]
        )
        
        chain = prompt | self.llm
        
        try:
            result = await chain.ainvoke({"answer": answer})
            import json
            content = result.content
            json_start = content.find("{")
            json_end = content.rfind("}") + 1
            if json_start >= 0 and json_end > json_start:
                return json.loads(content[json_start:json_end])
        except Exception as e:
            pass
        
        return {
            "is_compliant": True,
            "issues": [],
            "suggestion": ""
        }

    async def check_and_correct(self, answer: str, query: str = "") -> Dict[str, Any]:
        has_keywords, keywords = self.check_keywords(answer)
        
        if has_keywords:
            for keyword in keywords:
                if keyword in self.safe_responses:
                    return {
                        "original_answer": answer,
                        "corrected_answer": self.safe_responses[keyword],
                        "is_compliant": False,
                        "trigger_keywords": keywords
                    }
        
        llm_check = await self.check_compliance_llm(answer)
        
        if not llm_check["is_compliant"]:
            return {
                "original_answer": answer,
                "corrected_answer": self.safe_responses["default"],
                "is_compliant": False,
                "issues": llm_check["issues"]
            }
        
        return {
            "original_answer": answer,
            "corrected_answer": answer,
            "is_compliant": True,
            "issues": []
        }
