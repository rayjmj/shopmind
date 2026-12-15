"""上下文预算：短期记忆（checkpoint 历史）按消息数与字符上限裁剪后再喂给模型。"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from shopmind.core.config import settings


def message_text(message: Any) -> str:
    content = getattr(message, "content", "")
    return content if isinstance(content, str) else str(content)


def trim_history[MessageT](
    messages: Sequence[MessageT],
    *,
    max_messages: int | None = None,
    max_chars: int | None = None,
) -> list[MessageT]:
    """从最新消息往前保留，满足条数与字符预算；至少保留最新一条。"""
    limit_messages = max_messages or settings.history_max_messages
    limit_chars = max_chars or settings.history_max_chars
    kept: list[MessageT] = []
    used = 0
    for message in reversed(list(messages)):
        size = len(message_text(message))
        if kept and (len(kept) >= limit_messages or used + size > limit_chars):
            break
        kept.append(message)
        used += size
    kept.reverse()
    return kept


def dropped_count(total: int, kept: int) -> int:
    return max(0, total - kept)


__all__ = ["dropped_count", "message_text", "trim_history"]
