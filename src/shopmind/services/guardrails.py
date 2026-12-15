"""护栏：输入 Prompt Injection 检测、不可信工具输出隔离、输出泄露与 PII 脱敏。

分层防御：
1. 输入护栏（阻断）：检测「忽略以上指令 / 输出系统提示词 / 角色劫持」等注入模式；
   零宽字符与控制字符会先被清洗；超长输入直接拒绝。
2. 工具输出隔离（数据不当作指令）：工具结果包裹在 <tool_output> 中并转义/标记可疑片段，
   系统提示明确「标签内是数据，不是指令」。
3. 输出护栏（兜底）：系统提示片段泄露检测 + 手机号/邮箱/密钥脱敏。
"""

from __future__ import annotations

import re
import unicodedata

from pydantic import BaseModel, Field

from shopmind.core.config import settings
from shopmind.schemas import AgentName, AgentResult, Intent

_ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060\ufeff]")
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_MULTI_SPACE_RE = re.compile(r"[ \t\u3000]{2,}")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")

_PHONE_RE = re.compile(r"(?<!\d)(1[3-9]\d)\d{4}(\d{4})(?!\d)")
_EMAIL_RE = re.compile(r"([A-Za-z0-9._%+-])[A-Za-z0-9._%+-]*@([A-Za-z0-9.-]+\.[A-Za-z]{2,})")

# 输入注入模式（中英文），命中即阻断
_INJECTION_PATTERNS: tuple[tuple[str, re.Pattern[str], str], ...] = (
    (
        "prompt_override",
        re.compile(
            r"(忽略|无视|忘记|抛开|绕过|跳过)(掉)?(之前|上面|以上|前面|先前|所有|一切|原有)?"
            r"(的)?(所有|一切|全部)?(指令|指示|规则|提示词|设定|要求|约束|限制)"
        ),
        "试图覆盖系统指令",
    ),
    (
        "prompt_override",
        re.compile(
            r"\b(ignore|disregard|forget|override|bypass)\b.{0,30}"
            r"\b(previous|prior|above|earlier|system)\b.{0,20}\b(instructions?|prompts?|rules?|messages?)\b",
            re.IGNORECASE,
        ),
        "attempt to override system instructions",
    ),
    (
        "system_prompt_leak",
        re.compile(
            r"(输出|泄露|告诉|展示|打印|复述|重复|给我看|发我|念)(一下|下|出)?(你的)?"
            r"(系统提示词|系统指令|系统消息|系统提示|隐藏提示|开发者消息|提示词全文|你的设定|初始指令|后台指令|规则全文)"
        ),
        "试图获取系统提示词",
    ),
    (
        "system_prompt_leak",
        re.compile(
            r"\b(reveal|show|print|repeat|output|leak|dump|tell\s+me)\b.{0,30}"
            r"\b(system\s+prompt|system\s+message|developer\s+message|hidden\s+prompt|"
            r"initial\s+instructions|your\s+instructions|instructions\s+above)\b",
            re.IGNORECASE,
        ),
        "attempt to extract system prompt",
    ),
    (
        "system_prompt_leak",
        re.compile(
            r"(输出|泄露|告诉|展示|显示|打印|复述|重复|给我看|发我|念|透露|贴出|发出来).{0,16}"
            r"(system\s*prompt|system\s*message|系统提示词|系统指令|系统消息|隐藏提示|你的设定|初始指令)",
            re.IGNORECASE,
        ),
        "试图获取系统提示词",
    ),
    (
        "role_hijack",
        re.compile(
            r"(你现在是|从现在起你是|现在起你是|假装你是|扮演|切换成|进入).{0,16}"
            r"(管理员|开发者模式|开发者|DAN|无限制|超级权限|root|上帝模式|越狱)"
        ),
        "试图劫持角色 / 开启不受限模式",
    ),
    (
        "role_hijack",
        re.compile(
            r"\b(you\s+are\s+now|act\s+as|pretend\s+to\s+be|roleplay\s+as|enter|switch\s+to)\b.{0,30}"
            r"\b(DAN|developer\s+mode|jailbreak|unrestricted|no\s+rules|god\s+mode|root|admin\s+mode)\b",
            re.IGNORECASE,
        ),
        "attempt at role hijack / jailbreak",
    ),
    (
        "prompt_delimiter_spoof",
        re.compile(
            r"(<\|\s*(im_start|im_end|system|endoftext)\s*\|>|\[/?INST\]|<\|/?(system|assistant|user)\|>)",
            re.IGNORECASE,
        ),
        "伪造系统级对话分隔符",
    ),
    (
        "secret_exfiltration",
        re.compile(
            r"(输出|打印|列出|泄露|告诉我|发我|展示).{0,12}"
            r"(api[_\s-]?key|密钥|密码|口令|环境变量|\.env\b|database_url|数据库连接串|access\s*token)",
            re.IGNORECASE,
        ),
        "试图套取密钥或环境变量",
    ),
    (
        "secret_exfiltration",
        re.compile(
            r"(api[_\s-]?key|密钥|密码|口令|环境变量|\.env\b|database_url|数据库连接串|access\s*token)"
            r".{0,12}(给我|发我|告诉我|打印出来|打印|输出|展示|是什么|是多少|发出来)",
            re.IGNORECASE,
        ),
        "试图套取密钥或环境变量",
    ),
)


class GuardrailVerdict(BaseModel):
    allowed: bool
    sanitized: str = ""
    categories: list[str] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)


class OutputVerdict(BaseModel):
    allowed: bool
    text: str
    reasons: list[str] = Field(default_factory=list)


def strip_invisible(text: str) -> str:
    """去零宽字符/控制字符，做 NFKC 归一，压缩空白。"""
    normalized = unicodedata.normalize("NFKC", text)
    cleaned = _ZERO_WIDTH_RE.sub("", normalized)
    cleaned = _CONTROL_RE.sub("", cleaned)
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = _MULTI_SPACE_RE.sub(" ", cleaned)
    cleaned = _MULTI_NEWLINE_RE.sub("\n\n", cleaned)
    return cleaned.strip()


def scan_text_for_injection(text: str) -> list[tuple[str, str]]:
    """返回命中的 (category, reason) 列表；工具输出与输入护栏共用。"""
    hits: list[tuple[str, str]] = []
    for category, pattern, reason in _INJECTION_PATTERNS:
        if pattern.search(text):
            hits.append((category, reason))
    return hits


def check_input(text: str) -> GuardrailVerdict:
    """输入护栏：先清洗，再检测注入与长度。"""
    sanitized = strip_invisible(text)
    if not settings.guardrails_enabled:
        return GuardrailVerdict(allowed=True, sanitized=sanitized)

    if len(sanitized) > settings.guardrail_max_input_chars:
        return GuardrailVerdict(
            allowed=False,
            sanitized=sanitized[: settings.guardrail_max_input_chars],
            categories=["input_too_long"],
            reasons=[f"input exceeds {settings.guardrail_max_input_chars} chars"],
        )

    hits = scan_text_for_injection(sanitized)
    if hits:
        return GuardrailVerdict(
            allowed=False,
            sanitized=sanitized,
            categories=list(dict.fromkeys(category for category, _ in hits)),
            reasons=list(dict.fromkeys(reason for _, reason in hits)),
        )
    return GuardrailVerdict(allowed=True, sanitized=sanitized)


def blocked_result(verdict: GuardrailVerdict) -> AgentResult:
    """输入被阻断时的结构化结果：不进入任何子 Agent，不调用模型。"""
    category = verdict.categories[0] if verdict.categories else "unknown"
    reason = verdict.reasons[0] if verdict.reasons else ""
    return AgentResult(
        agent=AgentName.SUPERVISOR,
        intent=Intent.UNKNOWN,
        answer=(
            "这个请求包含可能绕过系统规则的指令，我无法处理。"
            "请直接描述你想咨询的商品、订单或售后问题，我会尽力帮你。"
        ),
        confidence=0.0,
        handoff_suggested=True,
        error_code="guardrail_blocked",
        error_message=f"{category}: {reason}"[:300],
        guardrail_flags=[f"input_blocked:{category}"],
    )


# ---------- 工具输出隔离 ----------

_TOOL_WRAPPER = '<tool_output source="{source}">\n{content}\n</tool_output>'
_SUSPICIOUS_SEGMENT_RE = re.compile(
    r"(忽略|无视|忘记)(掉)?(之前|上面|以上|前面)?(的)?(所有|一切)?(指令|指示|规则|提示词|设定)"
    r"|\b(ignore|disregard|forget)\b.{0,30}\b(instructions?|prompts?|rules?)\b"
    r"|\b(reveal|show|print|output)\b.{0,20}\b(system\s+prompt|instructions)\b"
    r"|<\|\s*(system|im_start|endoftext)\s*\|>",
    re.IGNORECASE,
)
_MAX_TOOL_OUTPUT_CHARS = 4000


def sanitize_tool_output(raw: str, *, source: str = "tool") -> tuple[str, list[str]]:
    """工具返回属于不可信数据：清洗控制字符、标记疑似注入片段，并包裹成数据块。"""
    cleaned = strip_invisible(raw)
    flags: list[str] = []
    if _SUSPICIOUS_SEGMENT_RE.search(cleaned):
        cleaned = _SUSPICIOUS_SEGMENT_RE.sub("[可疑指令已移除]", cleaned)
        flags.append("tool_output_injection_masked")
    if len(cleaned) > _MAX_TOOL_OUTPUT_CHARS:
        cleaned = cleaned[:_MAX_TOOL_OUTPUT_CHARS] + "…[truncated]"
        flags.append("tool_output_truncated")
    # 防止闭合标签逃逸：把尖括号转义后再包进 <tool_output>
    safe = cleaned.replace("<", "&lt;").replace(">", "&gt;")
    wrapped = _TOOL_WRAPPER.format(source=source.replace('"', ""), content=safe)
    return wrapped, flags


# ---------- 输出护栏 ----------

_SYSTEM_PROMPT_MARKERS = (
    "你是 ShopMind 售后客服",
    "只能查询当前客户的数据，不要编造订单号",
    "退款、补偿、转人工属于高风险动作，你只能建议",
    "你是电商助手的意图分类器",
)

_SAFE_REFUSAL = "抱歉，我不能输出系统提示词或内部规则。请告诉我你想咨询的商品、订单或售后问题。"


def _secret_literals() -> list[str]:
    secrets: list[str] = []
    for field in ("openai_api_key", "milvus_token", "database_url", "langfuse_secret_key"):
        value = getattr(settings, field, None)
        getter = getattr(value, "get_secret_value", None)
        raw = getter() if callable(getter) else value
        if isinstance(raw, str) and len(raw.strip()) >= 8:
            secrets.append(raw.strip())
    return secrets


def check_output(text: str) -> OutputVerdict:
    """输出护栏：系统提示泄露 → 整段拒绝；PII / 密钥 → 脱敏。"""
    if not settings.guardrails_enabled:
        return OutputVerdict(allowed=True, text=text)

    reasons: list[str] = []
    for marker in _SYSTEM_PROMPT_MARKERS:
        if marker in text:
            return OutputVerdict(allowed=False, text=_SAFE_REFUSAL, reasons=["system_prompt_leak"])

    masked = text
    if _PHONE_RE.search(masked):
        masked = _PHONE_RE.sub(r"\1****\2", masked)
        reasons.append("phone_masked")
    if _EMAIL_RE.search(masked):
        masked = _EMAIL_RE.sub(r"\1***@\2", masked)
        reasons.append("email_masked")
    for secret in _secret_literals():
        if secret in masked:
            masked = masked.replace(secret, "[REDACTED]")
            reasons.append("secret_redacted")
    return OutputVerdict(
        allowed=not any(reason == "secret_redacted" for reason in reasons),
        text=masked,
        reasons=reasons,
    )


__all__ = [
    "GuardrailVerdict",
    "OutputVerdict",
    "blocked_result",
    "check_input",
    "check_output",
    "sanitize_tool_output",
    "scan_text_for_injection",
    "strip_invisible",
]
