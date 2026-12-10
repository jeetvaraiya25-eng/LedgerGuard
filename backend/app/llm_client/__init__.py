"""Model client. Tests use FakeProvider. Gemini is used only when a key is configured."""

from app.config import Settings, get_settings
from app.llm_client.errors import ProviderError
from app.llm_client.fake import FakeProvider
from app.llm_client.gemini import GeminiProvider
from app.llm_client.openai_compatible import OpenAICompatibleProvider, configured_secondary
from app.llm_client.types import ModelRequest, ModelResponse, ModelUsage

__all__ = [
    "FakeProvider",
    "GeminiProvider",
    "OpenAICompatibleProvider",
    "configured_secondary",
    "ModelRequest",
    "ModelResponse",
    "ModelUsage",
    "ProviderError",
    "configured_provider",
]


def configured_provider(settings: Settings | None = None) -> GeminiProvider | None:
    """Return a Gemini client, or None when GEMINI_API_KEY is unset."""
    active = settings or get_settings()
    if not Settings.is_configured(active.gemini_api_key):
        return None
    return GeminiProvider(active)
