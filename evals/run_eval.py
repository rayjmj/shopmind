"""离线评测：在演示数据上验证路由、handoff、关键内容与审批标记。

用法：
    uv run python evals/run_eval.py
"""

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

from langgraph.checkpoint.memory import InMemorySaver

from shopmind.agent.supervisor import build_supervisor
from shopmind.schemas import AgentRequest, Scope

GOLDEN_SET = Path(__file__).with_name("golden_set.jsonl")


def load_cases() -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in GOLDEN_SET.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def evaluate(case: dict[str, Any], final: dict[str, Any]) -> list[str]:
    failures: list[str] = []
    if final["intent"] != case["expected_intent"]:
        failures.append(
            f"intent 期望 {case['expected_intent']}，实际 {final['intent']}"
        )

    expected_handoff = set(case.get("expected_handoff", []))
    actual_handoff = set(final.get("handoff", []))
    if expected_handoff and not expected_handoff.issubset(actual_handoff):
        failures.append(
            f"handoff 期望包含 {sorted(expected_handoff)}，实际 {sorted(actual_handoff)}"
        )

    for text in case.get("must_contain", []):
        if text not in final["answer"]:
            failures.append(f"answer 缺少 {text!r}")

    if case.get("requires_approval") and not final.get("pending_action"):
        failures.append("缺少 pending_action")
    return failures


async def main() -> int:
    cases = load_cases()
    graph = build_supervisor(None, checkpointer=InMemorySaver())
    failures = 0

    for index, case in enumerate(cases):
        role = case.get("role", "customer")
        request = AgentRequest(
            message=case["message"],
            user_id=f"eval-{index}",
            customer_id="a001" if role == "analyst" else "u001",
            role=role,
            scope=Scope.ANALYST if role == "analyst" else Scope.CONSUMER,
            session_id=f"eval-{index}",
        )
        output = await graph.ainvoke(
            {"request": request.model_dump()},
            config={"configurable": {"thread_id": f"eval-{index}"}},
        )
        case_failures = evaluate(case, output["final"])
        status = "PASS" if not case_failures else "FAIL"
        print(f"[{status}] {case['id']}: {case['message']}")
        for failure in case_failures:
            print(f"       - {failure}")
        failures += len(case_failures)

    print(f"\n{len(cases)} cases, {failures} failures")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
