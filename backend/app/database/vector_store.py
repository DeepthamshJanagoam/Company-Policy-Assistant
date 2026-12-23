"""Thin wrapper around a persistent ChromaDB collection (cosine similarity)."""
from pathlib import Path

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.errors import VectorStoreError
from app.models.domain import Chunk, RetrievedChunk

COLLECTION = "policy_chunks"


class VectorStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self._client = None
        self._collection_obj = None

    def _collection(self):
        if self._collection_obj is None:
            try:
                self.path.mkdir(parents=True, exist_ok=True)
                self._client = chromadb.PersistentClient(
                    path=str(self.path), settings=ChromaSettings(anonymized_telemetry=False)
                )
                self._collection_obj = self._client.get_or_create_collection(
                    COLLECTION, metadata={"hnsw:space": "cosine"}
                )
            except Exception as exc:  # noqa: BLE001
                raise VectorStoreError(f"Vector database (ChromaDB) is unavailable: {exc}") from exc
        return self._collection_obj

    def ping(self) -> bool:
        try:
            self._collection().count()
            return True
        except Exception:  # noqa: BLE001
            return False

    def count(self) -> int:
        try:
            return self._collection().count()
        except VectorStoreError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreError(f"Vector database error: {exc}") from exc

    def add_chunks(self, document_id: str, filename: str, chunks: list[Chunk], embeddings: list[list[float]]):
        if not chunks:
            return
        try:
            self._collection().add(
                ids=[f"{document_id}:{c.chunk_index}" for c in chunks],
                documents=[c.text for c in chunks],
                embeddings=embeddings,
                metadatas=[
                    {
                        "document_id": document_id,
                        "filename": filename,
                        "page": c.page if c.page is not None else -1,
                        "section": c.section or "",
                        "chunk_index": c.chunk_index,
                    }
                    for c in chunks
                ],
            )
        except VectorStoreError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreError(f"Could not store chunks in the vector database: {exc}") from exc

    def delete_document(self, document_id: str) -> None:
        try:
            self._collection().delete(where={"document_id": document_id})
        except VectorStoreError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreError(f"Could not delete chunks from the vector database: {exc}") from exc

    def query(self, embedding: list[float], top_k: int) -> list[RetrievedChunk]:
        col = self._collection()
        try:
            n = col.count()
            if n == 0:
                return []
            res = col.query(query_embeddings=[embedding], n_results=min(top_k, n))
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreError(f"Vector search failed: {exc}") from exc
        out: list[RetrievedChunk] = []
        for cid, text, meta, dist in zip(
            res["ids"][0], res["documents"][0], res["metadatas"][0], res["distances"][0]
        ):
            page = meta.get("page", -1)
            out.append(
                RetrievedChunk(
                    id=cid,
                    text=text,
                    document_id=meta["document_id"],
                    filename=meta["filename"],
                    page=None if page in (-1, None) else int(page),
                    section=meta.get("section") or None,
                    chunk_index=int(meta.get("chunk_index", 0)),
                    score=1.0 - float(dist),
                )
            )
        return out
