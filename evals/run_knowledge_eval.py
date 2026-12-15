"""知识库检索评测（真实链路：通义 Embedding → Milvus 混合检索 → RRF → 重排）。

用法（需本地 Milvus 已启动且已执行 ingest_knowledge）：
    .venv/bin/python evals/run_knowledge_eval.py [--top-k 3]

口径：
- hit@1 / hit@K：Top-K 结果里是否包含期望文档（按 doc_id 前缀匹配，允许 FAQ 与总则同答）；
- MRR：第一条相关结果排名的倒数均值；
- 术语覆盖：Top-1 命中片段里是否出现任一期望术语（粗粒度答案可用性检查，非语义评判）。
"""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
from typing import Any

from shopmind.repositories.policies import reset_knowledge_retriever, search_policies_hybrid

GOLDEN_SET = Path(__file__).with_name("knowledge_golden_set.jsonl")


def load_cases() -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in GOLDEN_SET.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def first_relevant_rank(hits: list[dict[str, Any]], prefixes: list[str]) -> int | None:
    for rank, hit in enumerate(hits, start=1):
        doc_id = str(hit.get("doc_id", ""))
        if any(doc_id.startswith(prefix) for prefix in prefixes):
            return rank
    return None


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--top-k", type=int, default=3)
    args = parser.parse_args()

    cases = load_cases()
    hit1 = hitk = 0
    reciprocal_sum = 0.0
    terms_ok = 0
    retriever_mode = "-"

    for case in cases:
        hits = await search_policies_hybrid(case["query"], top_k=args.top_k)
        if hits:
            retriever_mode = str(hits[0].get("retrieval", {}).get("retriever", "-"))
        rank = first_relevant_rank(hits, case["expected_docs"])
        top1_text = str(hits[0].get("content", "")) if hits else ""
        term_hit = any(term in top1_text for term in case["expected_terms"])
        terms_ok += int(term_hit)
        if rank is not None:
            hitk += 1
            hit1 += int(rank == 1)
            reciprocal_sum += 1.0 / rank
        if hits:
            top_doc = (
                f"{hits[0].get('doc_id', '-')} / "
                f"{str(hits[0].get('chapter', '-'))[:24]}"
            )
        else:
            top_doc = "无结果"
        status = "PASS" if rank == 1 and term_hit else "MISS"
        print(f"[{status}] {case['id']} {case['query']}")
        print(f"       rank={rank} term={'Y' if term_hit else 'N'} top1={top_doc}")

    total = len(cases)
    print("\n=== knowledge retrieval eval ===")
    print(f"retriever      : {retriever_mode}")
    print(f"cases          : {total}  (top_k={args.top_k})")
    print(f"hit@1          : {hit1}/{total} = {hit1 / total:.1%}")
    print(f"hit@{args.top_k}          : {hitk}/{total} = {hitk / total:.1%}")
    print(f"MRR            : {reciprocal_sum / total:.4f}")
    print(f"term coverage  : {terms_ok}/{total} = {terms_ok / total:.1%} (Top-1 片段)")

    reset_knowledge_retriever()
    return 0 if hitk == total and terms_ok == total else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
