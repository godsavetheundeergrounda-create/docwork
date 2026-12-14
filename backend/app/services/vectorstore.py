"""Qdrant wrapper — remote URL or embedded in-memory for local MVP."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Any
from uuid import uuid4

from qdrant_client import QdrantClient
from qdrant_client.http import models as qm

from app.core.config import get_settings
from docwork_models.embeddings import embed_text, embed_texts


@dataclass
class SearchHit:
    chunk_id: str
    version_id: str
    document_id: str
    text: str
    locator: str
    score: float


class VectorStore:
    def __init__(self) -> None:
        settings = get_settings()
        if settings.qdrant_url:
            self.client = QdrantClient(url=settings.qdrant_url)
        else:
            # Local persistent path under data/ — survives restarts without Docker
            path = str(settings.upload_dir.parent / "qdrant_local")
            self.client = QdrantClient(path=path)
        self.collection = settings.qdrant_collection
        self.dim = settings.embedding_dim
        self._ensure_collection()

    def _ensure_collection(self) -> None:
        names = {c.name for c in self.client.get_collections().collections}
        if self.collection not in names:
            self.client.create_collection(
                collection_name=self.collection,
                vectors_config=qm.VectorParams(size=self.dim, distance=qm.Distance.COSINE),
            )

    def upsert_chunks(
        self,
        *,
        document_id: str,
        version_id: str,
        chunks: list[dict[str, Any]],
    ) -> list[str]:
        """chunks: [{id, text, locator}] → returns point ids."""
        vectors = embed_texts([c["text"] for c in chunks])
        points: list[qm.PointStruct] = []
        point_ids: list[str] = []
        for chunk, vector in zip(chunks, vectors):
            pid = str(uuid4())
            point_ids.append(pid)
            points.append(
                qm.PointStruct(
                    id=pid,
                    vector=vector,
                    payload={
                        "chunk_id": chunk["id"],
                        "document_id": document_id,
                        "version_id": version_id,
                        "text": chunk["text"],
                        "locator": chunk["locator"],
                    },
                )
            )
        if points:
            self.client.upsert(collection_name=self.collection, points=points)
        return point_ids

    def search(
        self,
        *,
        query: str,
        document_id: str,
        version_id: str,
        top_k: int | None = None,
    ) -> list[SearchHit]:
        settings = get_settings()
        k = top_k or settings.retrieval_top_k
        vector = embed_text(query)
        response = self.client.query_points(
            collection_name=self.collection,
            query=vector,
            query_filter=qm.Filter(
                must=[
                    qm.FieldCondition(key="document_id", match=qm.MatchValue(value=document_id)),
                    qm.FieldCondition(key="version_id", match=qm.MatchValue(value=version_id)),
                ]
            ),
            limit=k,
        )
        hits: list[SearchHit] = []
        for r in response.points:
            payload = r.payload or {}
            hits.append(
                SearchHit(
                    chunk_id=str(payload.get("chunk_id", "")),
                    version_id=str(payload.get("version_id", "")),
                    document_id=str(payload.get("document_id", "")),
                    text=str(payload.get("text", "")),
                    locator=str(payload.get("locator", "")),
                    score=float(r.score or 0.0),
                )
            )
        return hits

    def delete_version(self, version_id: str) -> None:
        self.client.delete(
            collection_name=self.collection,
            points_selector=qm.FilterSelector(
                filter=qm.Filter(
                    must=[qm.FieldCondition(key="version_id", match=qm.MatchValue(value=version_id))]
                )
            ),
        )


@lru_cache
def get_vectorstore() -> VectorStore:
    return VectorStore()
