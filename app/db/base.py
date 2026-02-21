"""
app/db/base.py
--------------
Declarative base for all ORM models.
Import this base in every model file.
"""
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """
    All ORM models inherit from this.
    Provides type-aware column declarations.
    """
    pass