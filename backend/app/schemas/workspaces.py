"""Workspace schemas. Ownership is assigned by the server, not the client."""

from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator

from app.currency import normalize_currency


class WorkspaceCreate(BaseModel):
    """Create payload. ``owner_id`` is intentionally absent."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    currency: str | None = Field(default=None, max_length=3)

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("description", mode="before")
    @classmethod
    def strip_description(cls, value: object) -> object:
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value

    @field_validator("currency", mode="before")
    @classmethod
    def supported_currency(cls, value: object) -> object:
        if value is None or value == "":
            return None
        code = normalize_currency(value)
        if code is None:
            raise ValueError("Choose a supported currency.")
        return code


class WorkspaceUpdate(BaseModel):
    """Partial update. The owner cannot be reassigned by the client."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)

    @field_validator("name", "description", mode="before")
    @classmethod
    def strip_text(cls, value: object) -> object:
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value


class WorkspaceResponse(BaseModel):
    """Stored workspace. ``owner_id`` is returned and is not client authority."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    owner_id: UUID
    name: str
    description: str | None
    currency: str
    created_at: AwareDatetime
    updated_at: AwareDatetime
