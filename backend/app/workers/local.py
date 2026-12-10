"""In-process resume. This is not a distributed queue and it does not survive on its own.

A file checkpoint can be loaded by a later process. The financial grant is rechecked
against the source rows before it is restored.
"""

from typing import Any

from app.matching.config import MatchConfig
from app.orchestrator.budget import InvestigationBudget
from app.orchestrator.machine import InvestigationRun, run_investigation


def resume_local(
    bank: list[dict[str, Any]],
    ledger: list[dict[str, Any]],
    invoices: list[dict[str, Any]],
    checkpoint: dict[str, Any],
    *,
    provider: Any = None,
    budget: InvestigationBudget | None = None,
    mode: str = "multi_agent",
    session: Any = None,
    match_config: MatchConfig | None = None,
) -> InvestigationRun:
    return run_investigation(
        bank,
        ledger,
        invoices,
        provider=provider,
        budget=budget,
        mode=mode,  # type: ignore[arg-type]
        match_config=match_config,
        session=session,
        resume=checkpoint,
        run_id=str(checkpoint.get("run_id") or "") or None,
    )
