import httpx
import pytest

from app.config import Settings
from app.errors import ModelNotInstalled, OllamaUnavailable
from app.models.domain import PageText
from app.services.document_service import chunk_pages
from app.services.ollama_service import OllamaService


def test_chunks_respect_size_overlap_and_page():
    text = " ".join(f"Sentence number {i} is here." for i in range(60))
    chunks = chunk_pages([PageText(3, text), PageText(4, "Short page.")], size=300, overlap=60)
    assert all(len(c.text) <= 300 for c in chunks)
    assert {c.page for c in chunks} == {3, 4}
    first, second = chunks[0], chunks[1]
    assert second.text.split(".")[0].strip() in first.text  # overlap carried over
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))


def test_chunk_overlap_must_be_smaller_than_size():
    with pytest.raises(ValueError):
        chunk_pages([PageText(1, "x")], size=100, overlap=100)


def _svc(handler):
    return OllamaService(Settings(_env_file=None), transport=httpx.MockTransport(handler))


def test_ollama_embed_and_chat_parsing():
    def h(req):
        if req.url.path == "/api/embed":
            return httpx.Response(200, json={"embeddings": [[0.1, 0.2]] * len(req.read().decode().split('"input"')[1].split("],")[0].split('","'))})
        return httpx.Response(200, json={"message": {"content": "<think>x</think>Hello"}})
    s = _svc(h)
    assert s.chat([{"role": "user", "content": "hi"}]) == "Hello"
    assert len(s.embed(["a"])) == 1


def test_ollama_missing_model_message():
    s = _svc(lambda req: httpx.Response(404, json={"error": "model not found"}))
    with pytest.raises(ModelNotInstalled) as e:
        s.chat([{"role": "user", "content": "hi"}])
    assert "ollama pull gemma4:e2b" in e.value.message


def test_ollama_not_running_message():
    def h(req):
        raise httpx.ConnectError("refused")
    with pytest.raises(OllamaUnavailable):
        _svc(h).embed(["x"])
    assert _svc(h).ping() is None
