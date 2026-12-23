from app.services.ollama_service import OllamaService


class EmbeddingService:
    """nomic-embed-text expects task prefixes for best retrieval quality."""

    def __init__(self, ollama: OllamaService):
        self.ollama = ollama

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self.ollama.embed([f"search_document: {t}" for t in texts])

    def embed_query(self, text: str) -> list[float]:
        return self.ollama.embed([f"search_query: {text}"])[0]
