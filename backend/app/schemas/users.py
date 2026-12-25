"""Profile schemas. The profile id comes from the verified auth token later."""

from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator

from app.currency import normalize_currency


def _blank_to_none(value: object) -> object:
    if isinstance(value, str):
        stripped = value.strip()
        return stripped or None
    return value


class UserProfileWrite(BaseModel):
    """Fields a signed-in user may send. The user id is not one of them."""

    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, max_length=120)
    avatar_url: str | None = Field(default=None, max_length=2048)
    default_currency: str | None = Field(default=None, max_length=3)

    @field_validator("display_name", "avatar_url", mode="before")
    @classmethod
    def empty_text_is_unset(cls, value: object) -> object:
        return _blank_to_none(value)

    @field_validator("default_currency", mode="before")
    @classmethod
    def supported_default_currency(cls, value: object) -> object:
        if value is None or value == "":
            return None
        code = normalize_currency(value)
        if code is None:
            raise ValueError("Choose a supported currency.")
        return code


class UserProfileResponse(BaseModel):
    """Server profile record."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    display_name: str | None
    avatar_url: str | None
    default_currency: str
    created_at: AwareDatetime
    updated_at: AwareDatetime
