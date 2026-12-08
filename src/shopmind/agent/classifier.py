"""可选的 LLM 意图分类器：规则无法判断时再调用小模型。

没有配置模型密钥时返回 None，Supervisor 继续走规则兜底，
保证本地与 CI 不依赖外部模型。
"""

import structlog
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from shopmind.core.config import settings
from shopmind.schemas import Intent, Scope

logger = structlog.get_logger(__name__)

_SYSTEM = (
    "你是电商助手的意图分类器。只输出意图列表，可选值："
    "pre_sales（售前商品推荐）、after_sales（订单/售后）、analytics（经营问数）。"
    "无法判断时返回空列表。"
)


class IntentPlan(BaseModel):
    intents: list[Intent] = Field(default_factory=list)


async def classify_with_llm(message: str, scope: Scope) -> list[Intent] | None:
    if not settings.has_api_key:
        return None
    model = ChatOpenAI(
        model=settings.chat_model,
        api_key=settings.openai_api_key,
        base_url=settings.openai_base_url,
        temperature=0,
    ).with_structured_output(IntentPlan)
    try:
        plan = await model.ainvoke(
            [SystemMessage(content=_SYSTEM), HumanMessage(content=message)]
        )
    except Exception:  # noqa: BLE001 - 分类失败时回退到规则
        logger.exception("intent_classifier_failed")
        return None

    plan = IntentPlan.model_validate(plan)
    allowed = {Intent.PRE_SALES, Intent.AFTER_SALES, Intent.ANALYTICS}
    intents = [intent for intent in plan.intents if intent in allowed]
    if scope == Scope.CONSUMER and Intent.ANALYTICS in intents:
        intents.remove(Intent.ANALYTICS)
    return list(dict.fromkeys(intents)) or None
