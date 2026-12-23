"""Test fixtures. Ollama is replaced by FakeOllama (hashed bag-of-words embeddings + scripted chat),
so tests run fast and never load a real model."""
import hashlib
import io
import math
import re

import pymupdf
import pytest
from docx import Document
from fastapi.testclient import TestClient

from app.config import Settings
from app.container import build_services
from app.factory import create_app

ADMIN_PW = "Str0ng-test-password"
CLIENT_A = "client-A-" + "a" * 20
CLIENT_B = "client-B-" + "b" * 20

STOP = {"the", "a", "an", "of", "to", "is", "are", "do", "does", "how", "what", "i", "me", "my", "for", "in",
        "on", "and", "or", "be", "can", "by", "at", "it", "that", "this", "with", "as", "if", "you", "get",
        "many", "from", "per", "search_query", "search_document", "who", "which"}


def _stem(w: str) -> str:
    return w[:-1] if w.endswith("s") and len(w) > 3 else w


def fake_embed(text: str) -> list[float]:
    vec = [0.0] * 256
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w in STOP:
            continue
        vec[int(hashlib.md5(_stem(w).encode()).hexdigest(), 16) % 256] += 1.0
    n = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / n for v in vec]


class FakeOllama:
    def __init__(self):
        self.chat_calls: list[list[dict]] = []
        self.embed_inputs: list[str] = []
        self.reply = "[[NOT_FOUND]]"
        self.fail_embed: Exception | None = None

    def ping(self):
        return {"version": "fake"}

    def list_models(self):
        return ["gemma4:e2b", "nomic-embed-text:latest"]

    def has_model(self, name, installed=None):
        return True

    def embed(self, texts, batch_size=16):
        if self.fail_embed:
            raise self.fail_embed
        self.embed_inputs.extend(texts)
        return [fake_embed(t) for t in texts]

    def chat(self, messages):
        self.chat_calls.append(messages)
        return self.reply(messages) if callable(self.reply) else self.reply


def make_pdf(pages: list[str]) -> bytes:
    doc = pymupdf.open()
    for t in pages:
        page = doc.new_page()
        page.insert_textbox(pymupdf.Rect(50, 50, 550, 780), t, fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


def make_docx(paragraphs: list[str], page_break_after: int | None = None) -> bytes:
    d = Document()
    for i, p in enumerate(paragraphs):
        d.add_paragraph(p)
        if page_break_after is not None and i == page_break_after:
            d.add_page_break()
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


@pytest.fixture
def settings(tmp_path):
    return Settings(
        _env_file=None, chroma_dir=str(tmp_path / "chroma"), upload_dir=str(tmp_path / "up"),
        sqlite_path=str(tmp_path / "app.db"), similarity_threshold=0.2, out_of_domain_threshold=0.12,
        relative_margin=0.5, admin_username="admin", admin_password=ADMIN_PW, auth_secret="test-secret-test-secret-123",
        log_to_file=False, chat_per_minute_client=1000, chat_per_minute_ip=1000, admin_per_minute=1000,
        chunk_size=400, chunk_overlap=60,
    )


@pytest.fixture
def fake():
    return FakeOllama()


@pytest.fixture
def client(settings, fake):
    services = build_services(settings, ollama=fake)
    c = TestClient(create_app(settings, services))
    c.headers.update({"X-Client-Id": CLIENT_A})
    return c


@pytest.fixture
def admin(client):
    r = client.post("/api/auth/login", json={"username": "admin", "password": ADMIN_PW})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['token']}"}


LEAVE_P1 = "Leave Policy. Employees receive 18 days of paid annual leave per year. Annual leave needs 10 working days notice for 4 or more days."
LEAVE_P2 = "Sick leave: employees receive 10 days of paid sick leave per year. A medical certificate is required when sick leave exceeds 2 consecutive working days."
WFH = "Work from home policy. Eligible employees may work from home up to 2 days per week after probation. Manager approval is required."
CONDUCT = "Code of conduct. A medical certificate is required for sick leave longer than 3 consecutive days. Harassment is prohibited."


def upload(client, admin, name, content, replace=False):
    return client.post("/api/documents/upload", headers=admin, files={"file": (name, content)},
                       data={"replace": "true" if replace else "false"})


@pytest.fixture
def loaded(client, admin):
    """Leave policy (2 pages, PDF) + WFH policy (DOCX) indexed."""
    r1 = upload(client, admin, "leave.pdf", make_pdf([LEAVE_P1, LEAVE_P2]))
    r2 = upload(client, admin, "wfh.docx", make_docx([WFH]))
    assert r1.status_code == 200 and r2.status_code == 200, (r1.text, r2.text)
    return r1.json(), r2.json()
