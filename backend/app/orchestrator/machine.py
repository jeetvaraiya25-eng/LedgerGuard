"""Deterministic match, then a bounded investigation of only the unresolved cases."""

import json
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Literal

from app.agents.coordinator import coordinate
from app.agents.loop import run_agent
from app.agents.schemas import INVESTIGATOR_INSTRUCTION, VERIFIER_INSTRUCTION, InvestigatorTurn, VerifierTurn
from app.agents.trace import AgentEvent, now_iso
from app.integrity import authorize_proposal, gate_deterministic
from app.matching.config import MatchConfig
from app.matching.models import Decision
from app.matching.pipeline import reconcile
from app.matching.validate import load_records
from app.orchestrator.budget import InvestigationBudget
from app.tools.finance import CaseTools

Mode = Literal["single_agent", "multi_agent"]


@dataclass
class InvestigationRun:
    decisions: list[Decision]
    events: list[AgentEvent]
    model_calls: int
    input_tokens: int | None
    output_tokens: int | None
    cost_known: bool
    budget_exhausted: bool
    provider_configured: bool
    outcomes: dict[str, int] = field(default_factory=dict)
    timeouts: int = 0
    failed_count: int = 0
    run_id: str = ""
    integrity_authorized: int = 0
    integrity_denied: int = 0
    integrity_duration_ms: float = 0.0


def run_investigation(
    bank: list[dict[str, Any]],
    ledger: list[dict[str, Any]],
    invoices: list[dict[str, Any]],
    *,
    provider: Any,
    budget: InvestigationBudget | None = None,
    mode: Mode = "multi_agent",
    investigator_model: str = "gemini-3.5-flash",
    verifier_model: str = "gemini-3.5-flash",
    match_config: MatchConfig | None = None,
    run_id: str | None = None,
) -> InvestigationRun:
    active_budget = budget or InvestigationBudget()
    identity = run_id or f"run-{uuid.uuid4().hex[:12]}"
    started = time.perf_counter()
    config = match_config or MatchConfig()
    records = load_records(bank, ledger, invoices, config)
    outcome = reconcile(bank, ledger, invoices, config)
    gated = gate_deterministic(bank, ledger, invoices, outcome.decisions, config)
    by_id = {record.record_id: record for record in records}
    events = [
        _event(identity, "run", "orchestrator", "investigation_started", "received"),
        _event(identity, "run", "orchestrator", "state_transition", "deterministic_complete"),
    ]
    if provider is None:
        events.append(_event(identity, "run", "orchestrator", "model_request_failed", "deterministic_complete", error_category="missing_configuration"))
    events.extend(_integrity_events(identity, "run", gated.events))
    consumed = set(gated.committed_ids)
    for decision in gated.decisions:
        consumed.update(decision.duplicate_record_ids)
    model_calls = [0]
    usage: list[Any] = []
    produced: list[tuple[Decision, Decision, str]] = []
    budget_hit = provider is None
    integrity_denied = gated.denied
    integrity_duration = gated.duration_ms
    for decision in gated.decisions:
        investigation_id = "inv-" + "-".join(decision.record_ids)
        if decision.auto_resolved or provider is None:
            produced.append((decision, decision, "preserved" if decision.auto_resolved else "not_investigated"))
            continue
        if _over_budget(started, active_budget, model_calls[0]) or _cost_exhausted(active_budget, usage):
            budget_hit = True
            events.append(_event(identity, investigation_id, "orchestrator", "budget_exhausted", "coordinating", budget_status="exhausted"))
            produced.append((decision, decision, "budget_exhausted"))
            continue
        case_records = [by_id[record_id] for record_id in decision.record_ids]
        payload = _payload(decision, case_records)
        if len(case_records) > active_budget.max_case_records or len(json.dumps(payload)) > active_budget.max_payload_chars:
            budget_hit = True
            events.append(_event(identity, investigation_id, "orchestrator", "budget_exhausted", "collecting_cases", budget_status="exhausted"))
            produced.append((decision, decision, "budget_exhausted"))
            continue
        events.append(_event(identity, investigation_id, "investigator", "investigation_started", "investigating"))
        tools = CaseTools(case_records, decision.evidence, consumed)
        investigator = run_agent(
            provider=provider,
            budget=active_budget,
            model_calls=model_calls,
            schema=InvestigatorTurn,
            instruction=INVESTIGATOR_INSTRUCTION,
            payload=payload,
            tools=tools,
            agent="investigator",
            model=investigator_model,
        )
        usage.extend(investigator.usage)
        _usage_events(events, identity, investigation_id, "investigator", investigator, tools)
        if investigator.parsed is None:
            events.append(
                _event(
                    identity,
                    investigation_id,
                    "investigator",
                    "model_request_failed" if investigator.category != "budget_exhausted" else "budget_exhausted",
                    "validating_investigator",
                    error_category=investigator.category,
                    budget_status="exhausted" if investigator.category == "budget_exhausted" else "within_budget",
                )
            )
            if investigator.category == "budget_exhausted":
                budget_hit = True
            produced.append((decision, decision, investigator.category or "failed_investigation"))
            continue
        events.append(_event(identity, investigation_id, "investigator", "candidate_proposed", "validating_investigator"))
        verdict = None
        if mode == "multi_agent":
            events.append(_event(identity, investigation_id, "verifier", "verification_started", "verifying"))
            verified = run_agent(
                provider=provider,
                budget=active_budget,
                model_calls=model_calls,
                schema=VerifierTurn,
                instruction=VERIFIER_INSTRUCTION,
                payload={
                    "untrusted_payload": payload["untrusted_payload"],
                    "proposal_record_ids": list(decision.record_ids),
                    "proposal_next_action": investigator.parsed.get("next_action"),
                },
                tools=None,
                agent="verifier",
                model=verifier_model,
            )
            usage.extend(verified.usage)
            if verified.parsed is None:
                events.append(
                    _event(
                        identity,
                        investigation_id,
                        "verifier",
                        "model_request_failed",
                        "validating_verifier",
                        error_category=verified.category,
                    )
                )
                produced.append((decision, decision, verified.category or "failed_investigation"))
                continue
            verdict = verified.parsed.get("verdict")
            events.append(
                _event(
                    identity,
                    investigation_id,
                    "verifier",
                    "verification_completed",
                    "validating_verifier",
                    verdict=verdict,
                )
            )
        result = coordinate(
            decision,
            case_records,
            investigator.parsed,
            verdict,
            consumed,
            require_verifier=mode == "multi_agent",
        )
        chosen = result.decision
        label = result.outcome
        if investigator.parsed and investigator.parsed.get("allocation_record_ids"):
            auth = authorize_proposal(
                bank,
                ledger,
                invoices,
                decision,
                investigator.parsed,
                verdict,
                require_verifier=mode == "multi_agent",
                consumed=consumed,
                config=config,
            )
            events.extend(_integrity_events(identity, investigation_id, auth.events))
            integrity_duration += auth.duration_ms
            if auth.authorized:
                chosen = auth.decisions[0]
                consumed.update(auth.committed_ids)
                label = "authorized"
            else:
                integrity_denied += auth.denied
        events.append(
            _event(
                identity,
                investigation_id,
                "coordinator",
                _outcome_event(label),
                "coordinating",
                outcome=label,
                verdict=verdict,
            )
        )
        produced.append((decision, chosen, label))
    final = _drop_overlaps(produced)
    counts: dict[str, int] = {}
    decisions = []
    timeouts = 0
    failures = 0
    for _original, decision, label in final:
        decisions.append(decision)
        counts[label] = counts.get(label, 0) + 1
        if label == "timeout":
            timeouts += 1
        if label in {"failed_investigation", "schema_validation", "invalid_response", "unknown_tool", "invalid_arguments"}:
            failures += 1
    input_tokens, output_tokens = _token_totals(usage)
    events.append(_event(identity, "run", "orchestrator", "investigation_completed", "completed", budget_status="exhausted" if budget_hit else "within_budget"))
    return InvestigationRun(
        decisions=sorted(decisions, key=lambda item: item.record_ids),
        events=events,
        model_calls=model_calls[0],
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cost_known=False,
        budget_exhausted=budget_hit,
        provider_configured=provider is not None,
        outcomes=counts,
        timeouts=timeouts,
        failed_count=failures,
        run_id=identity,
        integrity_authorized=gated.authorized + sum(1 for _original, _decision, label in final if label == "authorized"),
        integrity_denied=integrity_denied,
        integrity_duration_ms=integrity_duration,
    )


def _drop_overlaps(produced: list[tuple[Decision, Decision, str]]) -> list[tuple[Decision, Decision, str]]:
    claims: dict[str, int] = {}
    accepted_labels = {"verified_candidate", "unverified_candidate"}
    for _original, decision, label in produced:
        if label not in accepted_labels:
            continue
        for record_id in decision.record_ids:
            claims[record_id] = claims.get(record_id, 0) + 1
    blocked = {record_id for record_id, count in claims.items() if count > 1}
    if not blocked:
        return produced
    revised = []
    for original, decision, label in produced:
        if label in accepted_labels and set(decision.record_ids) & blocked:
            revised.append((original, original, "conflicting_proposal"))
        else:
            revised.append((original, decision, label))
    return revised


def _payload(decision: Decision, records: list[Any]) -> dict[str, Any]:
    rows = []
    for record in records:
        body = record.as_source()
        for key in ("description", "counterparty", "reference"):
            body[key] = str(body[key])[:240]
        rows.append(body)
    return {
        "untrusted_payload": {
            "records": rows,
            "rule_id": decision.rule_id,
            "investigation": decision.investigation,
            "candidate_record_ids": list(decision.candidate_record_ids),
            "discrepancy_cents": decision.discrepancy_cents,
        }
    }


def _over_budget(started: float, budget: InvestigationBudget, calls: int) -> bool:
    return calls >= budget.max_model_calls or (time.perf_counter() - started) >= budget.max_seconds


def _cost_exhausted(budget: InvestigationBudget, usage: list[Any]) -> bool:
    if budget.cost_budget is None or not usage:
        return False
    if any(not item.cost_known or item.cost is None for item in usage):
        return False
    return sum(item.cost for item in usage) >= budget.cost_budget


def _token_totals(usage: list[Any]) -> tuple[int | None, int | None]:
    if not usage:
        return 0, 0
    inputs = []
    outputs = []
    for item in usage:
        if item.input_tokens is None or item.output_tokens is None:
            return None, None
        inputs.append(item.input_tokens)
        outputs.append(item.output_tokens)
    return sum(inputs), sum(outputs)


def _usage_events(events: list[AgentEvent], run_id: str, investigation_id: str, agent: str, result: Any, tools: CaseTools) -> None:
    for name in tools.calls:
        events.append(_event(run_id, investigation_id, agent, "evidence_retrieved", "investigating", tool_name=name, tool_summary=name))


def _integrity_events(run_id: str, investigation_id: str, items: list[Any]) -> list[AgentEvent]:
    mapped = []
    for item in items:
        mapped.append(
            _event(
                run_id,
                investigation_id,
                "integrity",
                item.event_type,
                "integrity",
                outcome=item.outcome,
                tool_summary=item.detail,
                rule_id=item.rule_id,
                policy_version=item.policy_version,
            )
        )
    return mapped


def _outcome_event(outcome: str) -> str:
    if outcome == "authorized":
        return "authorization_granted"
    if outcome == "verified_candidate":
        return "resolution_candidate_produced"
    if outcome in {"needs_human_review", "insufficient_evidence", "unverified_candidate"}:
        return "human_review_required"
    if outcome == "budget_exhausted":
        return "budget_exhausted"
    return "investigation_completed"


def _event(
    run_id: str,
    investigation_id: str,
    agent: str,
    event_type: str,
    state: str,
    **extra: Any,
) -> AgentEvent:
    return AgentEvent(
        run_id=run_id,
        investigation_id=investigation_id,
        agent=agent,
        event_type=event_type,
        state=state,
        timestamp=now_iso(),
        tool_name=extra.get("tool_name"),
        tool_summary=extra.get("tool_summary"),
        model=extra.get("model"),
        verdict=extra.get("verdict"),
        outcome=extra.get("outcome"),
        error_category=extra.get("error_category"),
        budget_status=extra.get("budget_status", "within_budget"),
        rule_id=extra.get("rule_id"),
        policy_version=extra.get("policy_version"),
    )
