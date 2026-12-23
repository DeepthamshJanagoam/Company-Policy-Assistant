"""Question-answering pipeline with backend-enforced policy-only behaviour."""
import re
from dataclasses import dataclass, field

from app.config import Settings
from app.database.vector_store import VectorStore
from app.models.domain import RetrievedChunk
from app.prompts.policy_prompt import NOT_FOUND, OUT_OF_SCOPE, SYSTEM_PROMPT, build_user_message
from app.services.ollama_service import OllamaService
from app.services.retrieval_service import RetrievalService

FALLBACK_MESSAGE = (
    "I couldn't find this information in the available company policy documents. "
    "Please contact HR or the relevant department for clarification."
)
OUT_OF_SCOPE_MESSAGE = (
    "I can only answer questions about company policies based on the uploaded policy documents. "
    "That question doesn't appear to be related to them. " + FALLBACK_MESSAGE
)
NO_DOCUMENTS_MESSAGE = (
    "No policy documents have been uploaded yet, so I can't answer questions. "
    "Please ask an administrator to upload the company policy documents."
)
CITE = re.compile(r"\[S(\d+)\]")


@dataclass
class AnswerResult:
    answer: str
    category: str  # answered | not_covered | out_of_scope | no_documents
    sources: list[dict] = field(default_factory=list)
    top_score: float | None = None


def _source(c: RetrievedChunk) -> dict:
    snippet = c.text if len(c.text) <= 1500 else c.text[:1500].rsplit(" ", 1)[0] + "…"
    return {
        "document_id": c.document_id, "filename": c.filename, "page": c.page,
        "section": c.section, "snippet": snippet, "score": round(c.score, 3),
    }


class RagService:
    def __init__(self, settings: Settings, ollama: OllamaService, retrieval: RetrievalService, store: VectorStore):
        self.s, self.ollama, self.retrieval, self.store = settings, ollama, retrieval, store

    def _retrieval_query(self, question: str, history: list[dict]) -> str:
        """Short follow-ups ("and for sick leave?") are enriched with the previous user question
        for retrieval only. History is never used as a source of facts."""
        if len(question.split()) <= 8:
            prev = [m["content"] for m in history if m["role"] == "user"]
            if prev:
                return f"{prev[-1]} {question}"
        return question

    def answer(self, question: str, history: list[dict] | None = None) -> AnswerResult:
        history = history or []
        if self.store.count() == 0:
            return AnswerResult(NO_DOCUMENTS_MESSAGE, "no_documents")

        result = self.retrieval.retrieve(self._retrieval_query(question, history))
        if not result.relevant:
            # Backend-enforced: no relevant chunk => the LLM is never called.
            if result.top_score is None or result.top_score < self.s.out_of_domain_threshold:
                return AnswerResult(OUT_OF_SCOPE_MESSAGE, "out_of_scope", top_score=result.top_score)
            return AnswerResult(FALLBACK_MESSAGE, "not_covered", top_score=result.top_score)

        chunks = result.relevant
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        for m in history[-(self.s.history_turns * 2):]:
            messages.append({"role": m["role"], "content": m["content"]})
        messages.append({"role": "user", "content": build_user_message(question, chunks)})
        raw = self.ollama.chat(messages)

        if NOT_FOUND in raw:
            return AnswerResult(FALLBACK_MESSAGE, "not_covered", top_score=result.top_score)
        if OUT_OF_SCOPE in raw:
            return AnswerResult(OUT_OF_SCOPE_MESSAGE, "out_of_scope", top_score=result.top_score)

        # Citations are built from retrieval metadata, never from model-written text.
        order: list[int] = []
        for m in CITE.finditer(raw):
            n = int(m.group(1))
            if 1 <= n <= len(chunks) and n not in order:
                order.append(n)
        if order:
            number = {n: i + 1 for i, n in enumerate(order)}
            text = CITE.sub(lambda m: f"[{number[int(m.group(1))]}]" if int(m.group(1)) in number else "", raw)
            sources = [_source(chunks[n - 1]) for n in order]
        else:
            text = CITE.sub("", raw)
            sources = [_source(c) for c in chunks]
        text = re.sub(r"[ \t]+([.,;])", r"\1", text).strip()
        return AnswerResult(text, "answered", sources, result.top_score)
