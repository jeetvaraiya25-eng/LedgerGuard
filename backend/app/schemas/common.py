"""Shared response models."""

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str


class ErrorResponse(BaseModel):
    code: str
    message: str
    detail: dict | list | None = None
