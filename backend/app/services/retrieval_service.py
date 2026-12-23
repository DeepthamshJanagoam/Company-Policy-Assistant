from dataclasses import dataclass, field

from app.config import Settings
from app.database.vector_store import VectorStore
from app.models.domain import RetrievedChunk
from app.services.embedding_service import EmbeddingService


@dataclass
class RetrievalResult:
    relevant: list[RetrievedChunk] = field(default_factory=list)
    top_score: float | None = None


class RetrievalService:
    def __init__(self, settings: Settings, embeddings: EmbeddingService, store: VectorStore):
        self.s, self.emb, self.store = settings, embeddings, store

    def retrieve(self, query: str) -> RetrievalResult:
        hits = self.store.query(self.emb.embed_query(query), self.s.retrieval_top_k)
        if not hits:
            return RetrievalResult()
        hits.sort(key=lambda h: h.score, reverse=True)
        top = hits[0].score
        relevant = [
            h for h in hits
            if h.score >= self.s.similarity_threshold and h.score >= top - self.s.relative_margin
        ]
        return RetrievalResult(relevant=relevant, top_score=top)
