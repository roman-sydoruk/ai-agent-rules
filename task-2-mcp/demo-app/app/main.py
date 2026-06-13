"""Minimal FastAPI app used as a live target for MCP server testing.

Follows the Task 1 ruleset: lifespan (rule 10), DI session (rule 4),
response_model (rule 3), guard clauses + 404 (rules 9, 5), full type hints (rule 7).
"""
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .db import get_db
from .models import User
from .schemas import UserCreate, UserOut


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    yield  # engine is module-level; nothing to open/close for this demo


app = FastAPI(title="MCP Demo API", lifespan=lifespan)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/users", response_model=list[UserOut])
async def list_users(
    limit: int = Query(50, le=100),
    offset: int = 0,
    db: AsyncSession = Depends(get_db),
) -> list[User]:
    stmt = select(User).order_by(User.id).limit(limit).offset(offset)
    return list((await db.execute(stmt)).scalars().all())


@app.get("/users/{user_id}", response_model=UserOut)
async def get_user(user_id: int, db: AsyncSession = Depends(get_db)) -> User:
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


@app.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def create_user(payload: UserCreate, db: AsyncSession = Depends(get_db)) -> User:
    user = User(
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=f"hashed::{payload.password}",  # demo only
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user
