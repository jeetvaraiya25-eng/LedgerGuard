"""Gemini client behavior that does not call the network."""

from app.agents.schemas import VerifierTurn
from app.config import Settings
from app.llm_client.gemini import GeminiProvider, _classify
from app.llm_client.types import ModelRequest


class _ApiError(Exception):
    def __init__(self, code: int | None = None, status: str | None = None) -> None:
        self.code = code
        self.status = status


def test_deadline_and_missing_model_categories() -> None:
    assert _classify(_ApiError(code=504, status="DEADLINE_EXCEEDED")).category == "timeout"
    assert _classify(_ApiError(status="DEADLINE_EXCEEDED")).category == "timeout"
    assert _classify(_ApiError(code=404)).category == "unavailable"
    assert _classify(_ApiError(code=400)).category == "invalid_response"
    assert _classify(_ApiError(code=429)).category == "rate_limit"


def test_structured_call_disables_thinking(monkeypatch) -> None:
    captured: dict[str, object] = {}

    class _Models:
        def generate_content(self, *, model: str, contents: str, config: object) -> object:
            captured["model"] = model
            captured["config"] = config
            captured["contents"] = contents

            class _Response:
                parsed = VerifierTurn(verdict="INSUFFICIENT_EVIDENCE")
                candidates = []
                usage_metadata = None

            return _Response()

    class _Client:
        def __init__(self, *args: object, **kwargs: object) -> None:
            self.models = _Models()

    import google.genai as genai

    monkeypatch.setattr(genai, "Client", _Client)
    provider = GeminiProvider(Settings(gemini_api_key="fake-test-key", gemini_model="gemini-3.5-flash"))
    response = provider.complete(
        ModelRequest(
            model="gemini-3.5-flash",
            system_instruction="instructions",
            payload={"untrusted_payload": {"note": "synthetic"}},
            schema=VerifierTurn,
            timeout_seconds=20,
            max_output_tokens=256,
            agent="verifier",
        )
    )
    config = captured["config"]
    thinking = config.thinking_config
    assert thinking.thinking_budget == 0
    assert thinking.include_thoughts is False
    assert response.parsed["verdict"] == "INSUFFICIENT_EVIDENCE"
    assert "fake-test-key" not in str(captured["contents"])
