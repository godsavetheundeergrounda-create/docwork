"""Compact deterministic embeddings (no heavy model download).

Uses hashing trick over character n-grams — good enough for demo RAG
and keeps the main agent context free of embedding model weights.
Replace with sentence-transformers / OpenAI embeddings in production.
"""

from __future__ import annotations

import hashlib
import math
import re

from app.core.config import get_settings

_TOKEN_RE = re.compile(r"[\wа-яА-ЯёЁ]+", re.UNICODE)


def _tokenize(text: str) -> list[str]:
    tokens = _TOKEN_RE.findall(text.lower())
    grams: list[str] = []
    for t in tokens:
        grams.append(t)
        if len(t) >= 3:
            for i in range(len(t) - 2):
                grams.append(t[i : i + 3])
    # bigrams of tokens
    for a, b in zip(tokens, tokens[1:]):
        grams.append(f"{a}_{b}")
    return grams


def embed_text(text: str) -> list[float]:
    dim = get_settings().embedding_dim
    vec = [0.0] * dim
    grams = _tokenize(text)
    if not grams:
        return vec
    for g in grams:
        h = hashlib.sha256(g.encode("utf-8")).digest()
        idx = int.from_bytes(h[:4], "little") % dim
        sign = 1.0 if h[4] % 2 == 0 else -1.0
        vec[idx] += sign
    # L2 normalize
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def embed_texts(texts: list[str]) -> list[list[float]]:
    return [embed_text(t) for t in texts]
