"""Bounded tool loop. A tool failure or a bad turn ends the case instead of retrying."""

import json
from typing import Any

from pydantic import BaseModel

from app.llm_client.errors import ProviderError
from app.llm_client.types import ModelRequest, ModelUsage
from app.orchestrator.budget import InvestigationBudget
from app.tools.finance import CaseTools, ToolError


class LoopStop(RuntimeError):
    def __init__(self, category: str) -> None:
        self.category = category
        super().__init__(category)


class LoopResult:
    def __init__(self, parsed: dict[str, Any] | None, usage: list[ModelUsage], category: str | None = None) -> None:
        self.parsed = parsed
        self.usage = usage
        self.category = category


def run_agent(
    *,
    provider: Any,
    budget: InvestigationBudget,
    model_calls: list[int],
    schema: type[BaseModel],
    instruction: str,
    payload: dict[str, Any],
    tools: CaseTools | None,
    agent: str,
    model: str,
) -> LoopResult:
    usage: list[ModelUsage] = []
    tool_calls = 0
    current = payload
    if budget.max_attempts < 1:
        return LoopResult(None, usage, "budget_exhausted")
    while True:
        if model_calls[0] >= budget.max_model_calls:
            return LoopResult(None, usage, "budget_exhausted")
        if len(json.dumps(current, sort_keys=True)) > budget.max_payload_chars:
            return LoopResult(None, usage, "budget_exhausted")
        model_calls[0] += 1
        try:
            response = provider.complete(
                ModelRequest(
                    model=model,
                    system_instruction=instruction,
                    payload=current,
                    schema=schema,
                    timeout_seconds=budget.timeout_seconds,
                    max_output_tokens=budget.max_output_tokens,
                    agent=agent,
                )
            )
        except ProviderError as exc:
            return LoopResult(None, usage, exc.category)
        usage.append(response.usage)
        parsed = response.parsed
        if schema.__name__ != "InvestigatorTurn" or parsed.get("action") != "tool":
            return LoopResult(parsed, usage, None)
        tool_calls += 1
        if tools is None or tool_calls > budget.max_tool_calls:
            return LoopResult(None, usage, "budget_exhausted")
        name = str(parsed.get("tool_name") or "")
        try:
            result = tools.call(name, _tool_arguments(parsed))
        except ToolError as exc:
            return LoopResult(None, usage, exc.category)
        current = {
            "untrusted_payload": payload.get("untrusted_payload"),
            "tool_result": {"name": name, "ok": True, "facts": _facts(result)},
        }


def _tool_arguments(parsed: dict[str, Any]) -> dict[str, Any]:
    return {
        "record_id": parsed.get("record_id") or "",
        "other_record_id": parsed.get("other_record_id") or "",
        "reference": parsed.get("reference") or "",
        "amounts_cents": parsed.get("amounts_cents") or [],
        "left_date": parsed.get("left_date") or "",
        "right_date": parsed.get("right_date") or "",
        "allocation_record_ids": parsed.get("allocation_record_ids") or [],
        "allocation_invoice_ids": parsed.get("allocation_invoice_ids") or [],
        "allocation_amounts": parsed.get("allocation_amounts") or [],
    }


def _facts(result: dict[str, Any]) -> dict[str, Any]:
    """Sanitized tool facts. Descriptions stay untrusted data, not instructions."""
    from app.tools.finance import public_facts

    return public_facts(result)


def _ids(result: dict[str, Any]) -> list[str]:
    if "record_id" in result and isinstance(result["record_id"], str):
        return [result["record_id"]]
    if "record_ids" in result and isinstance(result["record_ids"], list):
        return [item for item in result["record_ids"] if isinstance(item, str)]
    records = result.get("records")
    if isinstance(records, list):
        return [item.get("record_id") for item in records if isinstance(item, dict) and isinstance(item.get("record_id"), str)]
    return []
