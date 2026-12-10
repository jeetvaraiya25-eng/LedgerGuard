"""Provider failures. Messages name the category and do not include secrets or response bodies."""


class ProviderError(RuntimeError):
    """A model call did not return a usable structured response.

    The message is the category only. Retry timing is a number, never a header or a body.
    """

    def __init__(self, category: str, retry_after_seconds: float | None = None) -> None:
        self.category = category
        self.retry_after_seconds = retry_after_seconds
        super().__init__(category)
