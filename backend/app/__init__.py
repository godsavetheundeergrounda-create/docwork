"""Document Processing Service — backend package."""

from __future__ import annotations

import sys
from pathlib import Path

# Sibling packages live beside backend/ (llm, mcp, models, libs/contracts).
_ROOT = Path(__file__).resolve().parents[2]
for _pkg in (
    _ROOT / "libs" / "contracts",
    _ROOT / "models",
    _ROOT / "mcp",
    _ROOT / "llm",
):
    _path = str(_pkg)
    if _path not in sys.path:
        sys.path.insert(0, _path)

__version__ = "0.1.0"
