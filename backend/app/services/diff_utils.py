from __future__ import annotations

import difflib

from docwork_contracts.common import DiffHunk


def text_diff(old: str, new: str) -> list[DiffHunk]:
    """Git-like line diff as equal/insert/delete hunks."""
    old_lines = old.splitlines(keepends=True)
    new_lines = new.splitlines(keepends=True)
    matcher = difflib.SequenceMatcher(a=old_lines, b=new_lines)
    hunks: list[DiffHunk] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            hunks.append(DiffHunk(op="equal", text="".join(old_lines[i1:i2])))
        elif tag == "delete":
            hunks.append(DiffHunk(op="delete", text="".join(old_lines[i1:i2])))
        elif tag == "insert":
            hunks.append(DiffHunk(op="insert", text="".join(new_lines[j1:j2])))
        elif tag == "replace":
            hunks.append(DiffHunk(op="delete", text="".join(old_lines[i1:i2])))
            hunks.append(DiffHunk(op="insert", text="".join(new_lines[j1:j2])))
    return hunks
