"""结构化输出解析与 JSON Schema 校验。

模型返回的文本先经 `extract_json_object`（容忍 ```json 代码围栏和前后解释文字），
再用 Pydantic 模型 `model_validate` 做 Schema 校验；失败抛 `StructuredOutputError`，
调用方据此决定重试 / 修复提示词 / 回退规则，而不是把脏数据往下游传。
"""

from __future__ import annotations

import json
import re
from typing import Any

from pydantic import BaseModel, ValidationError

_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)


class StructuredOutputError(ValueError):
    """模型输出不是合法 JSON，或不符合 Pydantic Schema。"""


def extract_json_object(text: str) -> dict[str, Any]:
    candidate = (text or "").strip()
    match = _FENCE_RE.search(candidate)
    if match:
        candidate = match.group(1).strip()
    try:
        data = json.loads(candidate)
    except json.JSONDecodeError:
        start, end = candidate.find("{"), candidate.rfind("}")
        if start == -1 or end <= start:
            raise StructuredOutputError("no json object found in model output") from None
        try:
            data = json.loads(candidate[start : end + 1])
        except json.JSONDecodeError as exc:
            raise StructuredOutputError(f"invalid json: {exc.msg}") from exc
    if not isinstance(data, dict):
        raise StructuredOutputError("json root must be an object")
    return data


def parse_model_output[ModelT: BaseModel](model_cls: type[ModelT], text: str) -> ModelT:
    """解析 + 校验一步到位；失败统一成 StructuredOutputError。"""
    try:
        return model_cls.model_validate(extract_json_object(text))
    except ValidationError as exc:
        first = exc.errors()[0].get("msg", "invalid") if exc.errors() else "invalid"
        raise StructuredOutputError(
            f"schema validation failed for {model_cls.__name__}: "
            f"{exc.error_count()} error(s), first={first}"
        ) from exc


def schema_hint(model_cls: type[BaseModel]) -> str:
    """给模型看的 JSON Schema 摘要（用于提示词里约束输出格式）。"""
    schema = model_cls.model_json_schema()
    return json.dumps(
        {"required": schema.get("required", []), "properties": schema.get("properties", {})},
        ensure_ascii=False,
    )


__all__ = ["StructuredOutputError", "extract_json_object", "parse_model_output", "schema_hint"]
