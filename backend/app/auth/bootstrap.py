"""Ensure default admin exists so the company can sign in immediately."""

from __future__ import annotations

import logging

from sqlalchemy import func, select

from app.auth.passwords import hash_password
from app.core.config import get_settings
from app.db.models import User
from app.db.session import SessionLocal

logger = logging.getLogger("docwork.auth")


async def ensure_admin_user() -> None:
    settings = get_settings()
    async with SessionLocal() as session:
        count = (await session.execute(select(func.count()).select_from(User))).scalar_one()
        if count and count > 0:
            return
        admin = User(
            username=settings.admin_username,
            password_hash=hash_password(settings.admin_password),
            display_name="Администратор",
            is_admin=True,
        )
        session.add(admin)
        await session.commit()
        logger.info(
            "Created bootstrap admin user %r (change ADMIN_PASSWORD in production)",
            settings.admin_username,
        )
