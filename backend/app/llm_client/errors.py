"""Provider failures. Messages name the category and do not include secrets or response bodies."""


class ProviderError(RuntimeError):
    """A model call did not return a usable structured response."""

    def __init__(self, category: str) -> None:
        self.category = category
        super().__init__(category)
