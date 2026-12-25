"""Financial API payloads. Client-supplied owner ids are rejected."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class DatasetCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)


class SampleCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(default="Demonstration books", min_length=1, max_length=120)
    preset: Literal["small", "medium"] | None = None
    seed: int = Field(default=12, ge=0, le=1_000_000)


class JsonRecords(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_type: Literal["bank_statement", "ledger", "invoice"]
    filename: str = Field(min_length=1, max_length=128)
    records: list[dict]


class RunCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_id: UUID | None = None
    model_call_limit: int = Field(default=8, ge=0, le=40)
    confirm_fresh_reconciliation: bool = False


class ReviewActionBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["approve", "reject", "needs_investigation", "unresolved"]
    comment: str = Field(min_length=1, max_length=2000)
    allocation_record_ids: list[str] | None = None
    allocation_invoice_ids: list[str] | None = None
    allocation_amounts: list[int] | None = None


class ChaosExperimentBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scenario: str = Field(min_length=1, max_length=64)
    seed: int = Field(default=7, ge=0, le=1_000_000)


class PageQuery(BaseModel):
    page: int = 1
    page_size: int = 50
    workspace_id: UUID | None = None
