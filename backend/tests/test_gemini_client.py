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
    assert _classify(_ApiError(code=404)).category == "invalid_model"
    assert _classify(_ApiError(code=404, status="NOT_FOUND")).category == "invalid_model"
    assert _classify(_ApiError(code=404, status="UNAVAILABLE")).category == "unavailable"
    assert _classify(_ApiError(code=400)).category == "invalid_response"
    assert _classify(_ApiError(code=429)).category == "rate_limit"
    assert _classify(_ApiError(code=402)).category == "payment_required"


def test_missing_model_switches_to_the_configured_fallback() -> None:
    from pydantic import BaseModel

    from app.llm_client.errors import ProviderError
    from app.llm_client.types import ModelRequest, ModelResponse, ModelUsage
    from app.resilience.routing import ProviderRouter
    from app.resilience.session import RunSession

    class Tiny(BaseModel):
        value: str = "ok"

    class Primary:
        def __init__(self) -> None:
            self.models: list[str] = []

        def complete(self, request: ModelRequest) -> ModelResponse:
            self.models.append(request.model)
            if request.model == "missing-model":
                raise ProviderError("invalid_model")
            return ModelResponse(parsed={"value": "ok"}, model=request.model, duration_ms=0.0, finish_reason="stop", usage=ModelUsage())

    primary = Primary()
    session = RunSession(max_model_calls=4, rng_seed=1)
    router = ProviderRouter(primary, session, fallback_model="fallback-model")
    response = router.complete(ModelRequest("missing-model", "system", {}, Tiny, 1, 16, "investigator"))
    assert primary.models == ["missing-model", "fallback-model"]
    assert response.model == "fallback-model"
    assert session.mode == "FALLBACK_MODEL"
    assert session.retries == 0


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
