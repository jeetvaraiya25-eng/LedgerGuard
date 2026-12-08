"""SQLAlchemy declarative base. Importing this module does not connect."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Metadata shared by LedgerGuard application tables."""
