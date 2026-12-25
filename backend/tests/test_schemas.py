"""Schema validation. These tests do not touch a database."""

from datetime import datetime, timezone
from uuid import UUID

import pytest
from pydantic import ValidationError

from app.schemas.users import UserProfileResponse, UserProfileWrite
from app.schemas.workspaces import WorkspaceCreate, WorkspaceResponse, WorkspaceUpdate


def test_profile_write_rejects_client_user_id() -> None:
    with pytest.raises(ValidationError):
        UserProfileWrite.model_validate(
            {"display_name": "Ada", "id": "00000000-0000-0000-0000-000000000000"}
        )


def test_profile_write_limits_and_blank_values() -> None:
    profile = UserProfileWrite(display_name="  Ada  ", avatar_url="  ")
    assert profile.display_name == "Ada"
    assert profile.avatar_url is None
    with pytest.raises(ValidationError):
        UserProfileWrite(display_name="x" * 121)


def test_profile_response_requires_timezone_and_uuid() -> None:
    with pytest.raises(ValidationError):
        UserProfileResponse(
            id=UUID("00000000-0000-0000-0000-000000000000"),
            display_name=None,
            avatar_url=None,
            default_currency="USD",
            created_at=datetime(2026, 12, 8, 12, 0, 0),
            updated_at=datetime(2026, 12, 8, 12, 0, 0, tzinfo=timezone.utc),
        )
    created = UserProfileResponse(
        id=UUID("00000000-0000-0000-0000-000000000000"),
        display_name=None,
        avatar_url=None,
        default_currency="USD",
        created_at=datetime(2026, 12, 8, 12, 0, 0, tzinfo=timezone.utc),
        updated_at=datetime(2026, 12, 8, 12, 0, 0, tzinfo=timezone.utc),
    )
    assert created.id == UUID("00000000-0000-0000-0000-000000000000")
    assert "password" not in UserProfileResponse.model_fields
    assert "access_token" not in UserProfileResponse.model_fields


def test_workspace_create_rejects_owner_id_and_blank_name() -> None:
    workspace = WorkspaceCreate(name="  Close  ", description="  December  ")
    assert workspace.name == "Close"
    assert workspace.description == "December"
    with pytest.raises(ValidationError):
        WorkspaceCreate(name="   ")
    with pytest.raises(ValidationError):
        WorkspaceCreate.model_validate(
            {
                "name": "Close",
                "owner_id": "00000000-0000-0000-0000-000000000000",
            }
        )


def test_workspace_update_cannot_reassign_owner() -> None:
    updated = WorkspaceUpdate(name=" Books ")
    assert updated.name == "Books"
    with pytest.raises(ValidationError):
        WorkspaceUpdate.model_validate({"owner_id": "00000000-0000-0000-0000-000000000000"})


def test_workspace_response_uses_server_fields() -> None:
    now = datetime(2026, 12, 8, 12, 0, 0, tzinfo=timezone.utc)
    owner = UUID("11111111-1111-1111-1111-111111111111")
    workspace = WorkspaceResponse(
        id=UUID("22222222-2222-2222-2222-222222222222"),
        owner_id=owner,
        name="Close",
        description=None,
        currency="USD",
        created_at=now,
        updated_at=now,
    )
    assert workspace.owner_id == owner
    assert "password" not in WorkspaceResponse.model_fields
