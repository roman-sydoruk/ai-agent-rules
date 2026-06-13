"""Pydantic request/response schemas at the API boundary (CLAUDE.md rule 3)."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr


class UserOut(BaseModel):
    """Response model — note: no hashed_password, so it can never leak."""

    id: int
    email: EmailStr
    full_name: str
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str
    password: str
