"""SQLAlchemy database foundation. Importing this package does not connect."""

from app.database.base import Base

__all__ = ["Base"]
