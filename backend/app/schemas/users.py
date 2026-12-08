"""Profile schemas. The profile id comes from the verified auth token later."""

from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator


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

    @field_validator("display_name", "avatar_url", mode="before")
    @classmethod
    def empty_text_is_unset(cls, value: object) -> object:
        return _blank_to_none(value)


class UserProfileResponse(BaseModel):
    """Server profile record."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    display_name: str | None
    avatar_url: str | None
    created_at: AwareDatetime
    updated_at: AwareDatetime
