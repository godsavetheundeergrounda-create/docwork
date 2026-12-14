from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import require_viewer
from app.auth.identity import Viewer
from app.auth.passwords import hash_password, verify_password
from app.auth.tokens import create_access_token
from app.core.config import get_settings
from app.db.models import User
from app.db.session import get_session

router = APIRouter(prefix="/auth")
_NO_STORE = {"Cache-Control": "private, no-store"}


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=6, max_length=128)
    display_name: str = Field(default="", max_length=128)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict


def _user_public(user: User) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "name": user.display_name or user.username,
        "is_admin": user.is_admin,
    }


@router.post("/login", response_model=TokenOut)
async def login(
    body: LoginIn,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> TokenOut:
    response.headers.update(_NO_STORE)
    user = (
        await session.execute(select(User).where(User.username == body.username.strip()))
    ).scalar_one_or_none()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Неверный логин или пароль")
    token = create_access_token(user_id=user.id, username=user.username, is_admin=user.is_admin)
    return TokenOut(access_token=token, user=_user_public(user))


@router.post("/register", response_model=TokenOut, status_code=201)
async def register(
    body: RegisterIn,
    response: Response,
    session: AsyncSession = Depends(get_session),
) -> TokenOut:
    response.headers.update(_NO_STORE)
    settings = get_settings()
    if not settings.allow_self_register:
        raise HTTPException(403, "Самостоятельная регистрация отключена. Попросите администратора.")

    username = body.username.strip().lower()
    if not username.replace("_", "").replace(".", "").isalnum():
        raise HTTPException(400, "Логин: только латиница, цифры, _ и .")

    exists = (
        await session.execute(select(User).where(User.username == username))
    ).scalar_one_or_none()
    if exists:
        raise HTTPException(409, "Такой логин уже занят")

    user = User(
        username=username,
        password_hash=hash_password(body.password),
        display_name=(body.display_name.strip() or username),
        is_admin=False,
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)
    token = create_access_token(user_id=user.id, username=user.username, is_admin=user.is_admin)
    return TokenOut(access_token=token, user=_user_public(user))


@router.get("/me")
async def auth_me(
    response: Response,
    viewer: Viewer = Depends(require_viewer),
) -> dict:
    response.headers.update(_NO_STORE)
    return {
        "id": viewer.sub,
        "username": viewer.username,
        "name": viewer.name,
        "is_admin": viewer.is_admin,
    }
