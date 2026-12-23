from dataclasses import dataclass

from app.config import Settings
from app.database.db import Database
from app.database.vector_store import VectorStore
from app.ratelimit import SlidingWindowLimiter
from app.services.document_service import DocumentService
from app.services.embedding_service import EmbeddingService
from app.services.ollama_service import OllamaService
from app.services.rag_service import RagService
from app.services.retrieval_service import RetrievalService


@dataclass
class Limiters:
    login_failures: SlidingWindowLimiter
    chat_client: SlidingWindowLimiter
    chat_ip: SlidingWindowLimiter
    admin: SlidingWindowLimiter


@dataclass
class Services:
    settings: Settings
    db: Database
    store: VectorStore
    ollama: OllamaService
    embeddings: EmbeddingService
    documents: DocumentService
    retrieval: RetrievalService
    rag: RagService
    limiters: Limiters


def build_services(settings: Settings, ollama: OllamaService | None = None) -> Services:
    db = Database(settings.sqlite_file)
    store = VectorStore(settings.chroma_path)
    ollama = ollama or OllamaService(settings)
    emb = EmbeddingService(ollama)
    docs = DocumentService(settings, db, store, emb)
    retrieval = RetrievalService(settings, emb, store)
    rag = RagService(settings, ollama, retrieval, store)
    limiters = Limiters(
        login_failures=SlidingWindowLimiter(settings.login_max_failures, settings.login_window_seconds),
        chat_client=SlidingWindowLimiter(settings.chat_per_minute_client, 60),
        chat_ip=SlidingWindowLimiter(settings.chat_per_minute_ip, 60),
        admin=SlidingWindowLimiter(settings.admin_per_minute, 60),
    )
    return Services(settings, db, store, ollama, emb, docs, retrieval, rag, limiters)
