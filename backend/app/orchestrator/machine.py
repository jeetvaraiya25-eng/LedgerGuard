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
from app.integrity import gate_deterministic, review_proposal, settle_proposals
from app.resilience.checkpoint import (
    build_checkpoint,
    dataset_fingerprint,
    revalidate_grants,
    validate_checkpoint,
)
from app.resilience.events import resilience_event
from app.resilience.faults import FaultyTools
from app.resilience.session import prepare_provider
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
    processing_mode: str = "NORMAL"
    resilience_events: list[Any] = field(default_factory=list)
    retries: int = 0
    failovers: int = 0
    circuit_opens: int = 0
    avoided_calls: int = 0
    interrupted: bool = False
    checkpoint_id: str | None = None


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
    session: Any = None,
    resume: dict[str, Any] | None = None,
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
    call_limit = active_budget.max_model_calls
    if session is not None and session.max_model_calls is not None:
        call_limit = session.max_model_calls
    if provider is None and call_limit == 0:
        events.append(_event(identity, "run", "orchestrator", "model_skipped", "deterministic_complete", error_category="intentional_skip"))
    elif provider is None:
        events.append(_event(identity, "run", "orchestrator", "provider_not_configured", "deterministic_complete", error_category="missing_configuration"))
    events.extend(_integrity_events(identity, "run", gated.events))
    consumed = set(gated.committed_ids)
    for decision in gated.decisions:
        consumed.update(decision.duplicate_record_ids)
    fingerprint = dataset_fingerprint(bank, ledger, invoices)
    restored: dict[str, Decision] = {}
    ready: dict[str, dict[str, Any]] = {}
    starting_calls = 0
    if resume is not None:
        payload = validate_checkpoint(resume, fingerprint)
        restored = revalidate_grants(payload, bank, ledger, invoices, config)
        ready = {item["investigation_id"]: item for item in payload.get("ready", []) if isinstance(item, dict)}
        starting_calls = int(payload.get("model_calls_used") or 0)
        if session is not None:
            session.events.append(resilience_event("checkpoint_restored", identity, "run", checkpoint_id=payload.get("checkpoint_id"), processing_mode=payload.get("mode")))
    model_calls = [starting_calls]
    active_provider = provider
    if session is not None:
        session.model_calls = model_calls
        session.max_model_calls = active_budget.max_model_calls
        session.precharged = True
        session.run_id = identity
        session.mode = "DETERMINISTIC_ONLY" if provider is None else session.mode
        active_provider = prepare_provider(provider, session)
    usage: list[Any] = []
    produced: list[tuple[Decision, Decision, str]] = []
    staged: list[tuple] = []
    fallback = provider is None
    open_cases = 0
    interrupted = False
    budget_hit = False
    integrity_denied = gated.denied
    integrity_duration = gated.duration_ms
    for decision in gated.decisions:
        investigation_id = "inv-" + "-".join(decision.record_ids)
        if interrupted:
            produced.append((decision, decision, "interrupted"))
            continue
        if investigation_id in restored:
            chosen = restored[investigation_id]
            produced.append((decision, chosen, "resumed"))
            if chosen.auto_resolved:
                consumed.update(chosen.record_ids)
            if session is not None:
                session.events.append(resilience_event("investigation_resumed", identity, investigation_id, processing_mode=session.mode))
            continue
        saved = ready.get(investigation_id)
        if saved and saved.get("verdict_known"):
            staged.append((decision, decision, "resumed", _review_saved(bank, ledger, invoices, decision, saved, mode, consumed, config), saved.get("verdict")))
            continue
        if decision.auto_resolved or active_provider is None or fallback:
            produced.append((decision, decision, "preserved" if decision.auto_resolved else "not_investigated"))
            continue
        if _over_budget(started, active_budget, model_calls[0]) or _cost_exhausted(active_budget, usage):
            budget_hit = True
            events.append(_event(identity, investigation_id, "orchestrator", "budget_exhausted", "coordinating", budget_status="exhausted"))
            if session is not None:
                session.events.append(resilience_event("budget_exhausted", identity, investigation_id, processing_mode=session.mode, reason="budget_exhausted"))
            produced.append((decision, decision, "budget_exhausted"))
            continue
        if _should_interrupt(session, "before_investigator", open_cases):
            interrupted = True
            _capture(session, identity, fingerprint, "before_investigator", [], [investigation_id], [], [], model_calls[0])
            produced.append((decision, decision, "interrupted"))
            continue
        open_cases += 1
        case_records = [by_id[record_id] for record_id in decision.record_ids]
        case_payload = _payload(decision, case_records)
        if len(case_records) > active_budget.max_case_records or len(json.dumps(case_payload)) > active_budget.max_payload_chars:
            budget_hit = True
            events.append(_event(identity, investigation_id, "orchestrator", "budget_exhausted", "collecting_cases", budget_status="exhausted"))
            produced.append((decision, decision, "budget_exhausted"))
            continue
        events.append(_event(identity, investigation_id, "investigator", "investigation_started", "investigating"))
        tools = CaseTools(case_records, decision.evidence, consumed)
        if session is not None and session.faults is not None and session.faults.enabled and session.faults.by_stage.get("tool"):
            tools = FaultyTools(tools, session.faults, session.sleeper)
        investigator = None
        if not (saved and saved.get("investigator_done")):
            if session is not None:
                session.investigation_id = investigation_id
            investigator = run_agent(
                provider=active_provider,
                budget=active_budget,
                model_calls=model_calls,
                schema=InvestigatorTurn,
                instruction=INVESTIGATOR_INSTRUCTION,
                payload=case_payload,
                tools=tools,
                agent="investigator",
                model=investigator_model,
            )
        parsed = _proposal_from_ready(saved) if investigator is None and saved else None
        if investigator is not None:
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
                if session is not None and session.mode == "DETERMINISTIC_ONLY":
                    fallback = True
                    session.events.append(resilience_event("deterministic_fallback_activated", identity, investigation_id, processing_mode="DETERMINISTIC_ONLY", reason=investigator.category))
                produced.append((decision, decision, investigator.category or "failed_investigation"))
                continue
            parsed = investigator.parsed
        if parsed is None:
            produced.append((decision, decision, "failed_investigation"))
            continue
        events.append(_event(identity, investigation_id, "investigator", "candidate_proposed", "validating_investigator"))
        if _should_interrupt(session, "after_investigator", open_cases - 1) or _should_interrupt(session, "before_verifier", open_cases - 1):
            interrupted = True
            _capture(session, identity, fingerprint, "after_investigator", [], [investigation_id], [], [_ready_row(investigation_id, decision, parsed, None)], model_calls[0])
            produced.append((decision, decision, "interrupted"))
            continue
        verdict = saved.get("verdict") if saved and saved.get("verdict_known") else None
        if mode == "multi_agent" and not (saved and saved.get("verdict_known")):
            events.append(_event(identity, investigation_id, "verifier", "verification_started", "verifying"))
            if session is not None:
                session.investigation_id = investigation_id
            verified = run_agent(
                provider=active_provider,
                budget=active_budget,
                model_calls=model_calls,
                schema=VerifierTurn,
                instruction=VERIFIER_INSTRUCTION,
                payload={
                    "untrusted_payload": case_payload["untrusted_payload"],
                    "proposal_record_ids": list(decision.record_ids),
                    "proposal_next_action": parsed.get("next_action"),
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
                if session is not None and session.mode == "DETERMINISTIC_ONLY":
                    fallback = True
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
        if _should_interrupt(session, "after_verifier", open_cases - 1):
            interrupted = True
            _capture(session, identity, fingerprint, "after_verifier", [], [investigation_id], [], [_ready_row(investigation_id, decision, parsed, verdict)], model_calls[0])
            produced.append((decision, decision, "interrupted"))
            continue
        result = coordinate(
            decision,
            case_records,
            parsed,
            verdict,
            consumed,
            require_verifier=mode == "multi_agent",
        )
        if parsed.get("allocation_record_ids"):
            staged.append((decision, result.decision, result.outcome, review_proposal(
                bank,
                ledger,
                invoices,
                decision,
                parsed,
                verdict,
                require_verifier=mode == "multi_agent",
                consumed=consumed,
                config=config,
            ), verdict))
        else:
            events.append(
                _event(
                    identity,
                    investigation_id,
                    "coordinator",
                    _outcome_event(result.outcome),
                    "coordinating",
                    outcome=result.outcome,
                    verdict=verdict,
                )
            )
            produced.append((decision, result.decision, result.outcome))
    if session is not None and session.interrupt_stage == "before_authorization" and not session.interrupt_fired:
        interrupted = True
        session.interrupt_fired = True
        _capture(session, identity, fingerprint, "before_authorization", [], [], [], [_ready_from_review(item) for item in staged], model_calls[0])
        for decision, _coordinated, _label, _review, _verdict in staged:
            produced.append((decision, decision, "interrupted"))
        staged = []
    if staged:
        for decision, coordinated, label, review, _verdict in staged:
            integrity_duration += review.duration_ms
        settled = settle_proposals([item[3] for item in staged], bank, ledger, invoices, consumed, config)
        for (decision, coordinated, label, _review, _verdict), auth in zip(staged, settled, strict=True):
            events.extend(_integrity_events(identity, "inv-" + "-".join(decision.record_ids), auth.events))
            if auth.authorized:
                produced.append((decision, auth.decisions[0], "authorized"))
                events.append(_event(identity, "inv-" + "-".join(decision.record_ids), "coordinator", "authorization_granted", "coordinating", outcome="authorized"))
            else:
                integrity_denied += auth.denied
                failed = set(auth.verdicts[0].failed_checks) if auth.verdicts else set()
                if "competing_proposal" in failed:
                    produced.append((decision, decision, "conflicting_proposal"))
                else:
                    produced.append((decision, coordinated, label))
                events.append(_event(identity, "inv-" + "-".join(decision.record_ids), "coordinator", _outcome_event(label), "coordinating", outcome=label))
        if session is not None and session.interrupt_stage == "after_authorization":
            interrupted = True
            _capture(session, identity, fingerprint, "after_authorization", [], [], _grants(produced), [], model_calls[0])
        elif session is not None and session.interrupt_stage == "before_checkpoint":
            interrupted = True
        elif session is not None:
            _capture(session, identity, fingerprint, "completed", [], [], _grants(produced), [], model_calls[0])
    elif session is not None and session.interrupt_stage == "before_checkpoint":
        interrupted = True
    elif session is not None and session.store is not None and not session.interrupt_fired:
        _capture(session, identity, fingerprint, "completed", [], [], _grants(produced), [], model_calls[0])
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
        processing_mode="DETERMINISTIC_ONLY" if provider is None else (session.mode if session is not None else "NORMAL"),
        resilience_events=list(session.events) if session is not None else [],
        retries=session.retries if session is not None else 0,
        failovers=session.failovers if session is not None else 0,
        circuit_opens=session.circuit_opens if session is not None else 0,
        avoided_calls=session.avoided if session is not None else 0,
        interrupted=interrupted,
        checkpoint_id=None if session is None or session.last_checkpoint is None else session.last_checkpoint.get("checkpoint_id"),
    )


def _should_interrupt(session: Any, stage: str, index: int) -> bool:
    if session is None or session.interrupt_fired or session.interrupt_stage != stage:
        return False
    if index != session.interrupt_on_investigation:
        return False
    session.interrupt_fired = True
    return True


def _capture(session: Any, run_id: str, fingerprint: str, stage: str, completed: list, pending: list, grants: list, ready: list, model_calls_used: int) -> None:
    if session is None:
        return
    if stage == "before_checkpoint":
        return
    session.checkpoint_version += 1
    payload = build_checkpoint(
        run_id=run_id,
        fingerprint=fingerprint,
        stage=stage,
        completed=completed,
        pending=pending,
        grants=grants,
        ready=ready,
        mode=session.mode,
        model_calls_used=model_calls_used,
        retries_used=session.retries,
        version=session.checkpoint_version,
    )
    session.last_checkpoint = payload
    if session.store is not None:
        session.store.save(payload)
    session.events.append(
        resilience_event(
            "checkpoint_created",
            run_id,
            "run",
            checkpoint_id=payload["checkpoint_id"],
            processing_mode=session.mode,
            reason=stage,
        )
    )


def _ready_row(investigation_id: str, decision: Decision, parsed: dict[str, Any], verdict: str | None) -> dict[str, Any]:
    return {
        "allocation_amounts": list(parsed.get("allocation_amounts") or []),
        "allocation_invoice_ids": list(parsed.get("allocation_invoice_ids") or []),
        "allocation_record_ids": list(parsed.get("allocation_record_ids") or []),
        "discrepancy_cents": parsed.get("discrepancy_cents") if isinstance(parsed.get("discrepancy_cents"), int) else 0,
        "investigation_id": investigation_id,
        "investigator_done": True,
        "outstanding_cents": parsed.get("outstanding_cents") if isinstance(parsed.get("outstanding_cents"), int) else 0,
        "record_ids": list(decision.record_ids),
        "verdict": verdict,
        "verdict_known": verdict is not None,
    }


def _ready_from_review(item: tuple) -> dict[str, Any]:
    decision, _coordinated, _label, review, verdict = item
    amounts = []
    invoices = []
    records = []
    for allocation in review.allocations or []:
        records.append(allocation.record_id)
        invoices.append(allocation.invoice_id)
        amounts.append(allocation.amount_cents)
    return {
        "allocation_amounts": amounts,
        "allocation_invoice_ids": invoices,
        "allocation_record_ids": records,
        "discrepancy_cents": 0,
        "investigation_id": "inv-" + "-".join(decision.record_ids),
        "investigator_done": True,
        "outstanding_cents": review.assessment.outstanding_cents,
        "record_ids": list(decision.record_ids),
        "verdict": verdict,
        "verdict_known": True,
    }


def _review_saved(bank, ledger, invoices, decision, saved, mode, consumed, config):
    return review_proposal(
        bank,
        ledger,
        invoices,
        decision,
        _proposal_from_ready(saved),
        saved.get("verdict"),
        require_verifier=mode == "multi_agent",
        consumed=consumed,
        config=config,
    )


def _proposal_from_ready(saved: dict[str, Any]) -> dict[str, Any]:
    return {
        "allocation_amounts": list(saved.get("allocation_amounts") or []),
        "allocation_invoice_ids": list(saved.get("allocation_invoice_ids") or []),
        "allocation_record_ids": list(saved.get("allocation_record_ids") or []),
        "discrepancy_cents": int(saved.get("discrepancy_cents") or 0),
        "next_action": "propose_candidate",
        "outstanding_cents": int(saved.get("outstanding_cents") or 0),
    }


def _grants(produced: list[tuple[Decision, Decision, str]]) -> list[dict[str, Any]]:
    grants = []
    for _original, decision, _label in produced:
        if not decision.auto_resolved:
            continue
        allocations = []
        for group in decision.groups:
            for item in group.get("allocations") or []:
                if isinstance(item, dict) and type(item.get("amount_cents")) is int:
                    allocations.append(
                        {
                            "amount_cents": item["amount_cents"],
                            "invoice_id": item.get("invoice_id"),
                            "record_id": item.get("record_id"),
                        }
                    )
        if allocations:
            grants.append({"allocations": allocations, "record_ids": list(decision.record_ids)})
    return grants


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
    currencies = {str(body.get("currency") or "") for body in rows}
    return {
        "untrusted_payload": {
            "records": rows,
            "currency": next(iter(currencies)) if len(currencies) == 1 else None,
            "amount_unit": "integer_minor_units",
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
