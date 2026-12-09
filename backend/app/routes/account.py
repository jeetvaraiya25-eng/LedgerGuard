"""Signed-in profile and private workspace routes.

The user id always comes from the verified access token. A client-supplied id
is not accepted.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from app.exceptions import AppError
from app.schemas.users import UserProfileResponse, UserProfileWrite
from app.schemas.workspaces import WorkspaceCreate, WorkspaceResponse
from app.security.access import (
    AccountStore,
    create_own_workspace,
    get_account_store,
    save_own_profile,
)
from app.security.dependencies import get_current_user_id

router = APIRouter(tags=["account"])


@router.get("/me", response_model=UserProfileResponse)
def read_me(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    store: Annotated[AccountStore, Depends(get_account_store)],
) -> UserProfileResponse:
    profile = store.get_profile(user_id)
    if profile is None:
        raise AppError(code="profile_missing", message="Create your profile to continue.", status_code=404)
    return UserProfileResponse.model_validate(profile)


@router.put("/me", response_model=UserProfileResponse)
def save_me(
    body: UserProfileWrite,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    store: Annotated[AccountStore, Depends(get_account_store)],
) -> UserProfileResponse:
    profile = save_own_profile(store, user_id, body)
    return UserProfileResponse.model_validate(profile)


@router.get("/workspaces", response_model=list[WorkspaceResponse])
def read_workspaces(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    store: Annotated[AccountStore, Depends(get_account_store)],
) -> list[WorkspaceResponse]:
    return [WorkspaceResponse.model_validate(item) for item in store.list_workspaces(user_id)]


@router.post("/workspaces", response_model=WorkspaceResponse, status_code=201)
def create_workspace(
    body: WorkspaceCreate,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    store: Annotated[AccountStore, Depends(get_account_store)],
) -> WorkspaceResponse:
    workspace = create_own_workspace(store, user_id, body)
    return WorkspaceResponse.model_validate(workspace)


@router.get("/workspaces/{workspace_id}", response_model=WorkspaceResponse)
def read_workspace(
    workspace_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    store: Annotated[AccountStore, Depends(get_account_store)],
) -> WorkspaceResponse:
    workspace = store.get_workspace(user_id, workspace_id)
    if workspace is None:
        raise AppError(code="not_found", message="That workspace was not found.", status_code=404)
    return WorkspaceResponse.model_validate(workspace)
