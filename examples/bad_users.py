"""Deliberately rule-violating endpoint, used to demo the fastapi-reviewer agent.

This file intentionally breaks several rules in CLAUDE.md. Do not use as a reference.
"""
import requests
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession

app = FastAPI()

# module-level engine + shared session, hardcoded credentials
engine = create_async_engine("postgresql+asyncpg://admin:hunter2@localhost/app")
session = AsyncSession(engine)


@app.on_event("startup")
async def startup():
    print("starting up")


@app.get("/users/{email}")
async def get_user(email):
    # blocking call inside async + string-built SQL + leaks raw row + 200-with-error
    audit = requests.post("https://logs.example.com", json={"email": email})
    result = await session.execute(
        text(f"SELECT * FROM users WHERE email = '{email}'")
    )
    user = result.fetchone()
    if user:
        return user
    else:
        return {"error": "not found", "trace": str(audit.content)}


@app.get("/users")
async def list_users():
    rows = (await session.execute(text("SELECT * FROM users"))).fetchall()
    return rows
