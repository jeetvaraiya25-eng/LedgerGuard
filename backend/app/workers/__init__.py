"""Local recovery entry. No distributed worker is implemented."""

from app.workers.local import resume_local

__all__ = ["resume_local"]
