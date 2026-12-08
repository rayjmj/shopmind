"""售后政策检索。

当前用演示语料 + 关键词打分；后续可替换为 Milvus 向量检索 + 引用。
"""

from typing import Any

from shopmind.data.demo import DEMO_POLICIES


def search_policies(query: str, *, top_k: int = 2) -> list[dict[str, Any]]:
    scored: list[tuple[int, dict[str, Any]]] = []
    for policy in DEMO_POLICIES:
        score = sum(1 for tag in policy["tags"] if tag in query)
        if score:
            scored.append((score, dict(policy)))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [policy for _, policy in scored[:top_k]]
