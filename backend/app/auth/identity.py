"""Authenticated company user (login/password + JWT)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Viewer:
    """Stable shape used by ownership / rate-limit helpers."""

    sub: str  # user id
    username: str
    name: str
    is_admin: bool = False
