"""Hard stop for one investigation run. Hitting a limit escalates the remaining cases."""

from dataclasses import dataclass


@dataclass(frozen=True)
class InvestigationBudget:
    max_model_calls: int = 8
    max_seconds: float = 45.0
    max_tool_calls: int = 4
    max_attempts: int = 1
    timeout_seconds: float = 20.0
    max_output_tokens: int = 2048
    max_case_records: int = 12
    max_payload_chars: int = 20000
    cost_budget: float | None = None

    @classmethod
    def from_settings(cls, settings: object) -> "InvestigationBudget":
        return cls(
            max_model_calls=int(getattr(settings, "max_model_calls")),
            max_seconds=float(getattr(settings, "max_investigation_seconds")),
            max_tool_calls=int(getattr(settings, "max_tool_calls")),
            max_attempts=int(getattr(settings, "max_investigation_attempts")),
            timeout_seconds=float(getattr(settings, "gemini_timeout_seconds")),
            max_output_tokens=int(getattr(settings, "gemini_max_output_tokens")),
        )
