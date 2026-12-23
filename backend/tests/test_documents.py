from tests.conftest import LEAVE_P1, WFH, make_docx, make_pdf, upload


def test_admin_required(client):
    assert client.get("/api/documents").status_code == 401
    r = client.post("/api/documents/upload", files={"file": ("a.pdf", make_pdf(["x"]))})
    assert r.status_code == 401
    assert client.delete("/api/documents/abc").status_code == 401
    bad = client.post("/api/auth/login", json={"username": "admin", "password": "nope"})
    assert bad.status_code == 401
    assert client.get("/api/documents", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_employees_can_still_chat(client):
    assert client.post("/api/chat", json={"question": "hello policy"}).status_code == 200


def test_upload_pdf_and_docx_indexed(client, admin, loaded):
    docs = client.get("/api/documents", headers=admin).json()
    assert {d["filename"]: d["status"] for d in docs} == {"leave.pdf": "indexed", "wfh.docx": "indexed"}
    assert all(d["chunk_count"] > 0 for d in docs)
    assert next(d for d in docs if d["filename"] == "leave.pdf")["page_count"] == 2


def test_docx_with_page_breaks_gets_page_numbers(client, admin, fake):
    r = upload(client, admin, "x.docx", make_docx(["Page one text about travel.", "Page two text about hotels."], 0))
    assert r.json()["page_count"] == 2


def test_invalid_file_type(client, admin):
    r = upload(client, admin, "notes.txt", b"hello")
    assert r.status_code == 400 and r.json()["code"] == "invalid_file_type"


def test_corrupted_pdf_recorded_as_failed(client, admin):
    r = upload(client, admin, "bad.pdf", b"%PDF-1.4 this is not a pdf")
    assert r.status_code == 422
    doc = client.get("/api/documents", headers=admin).json()[0]
    assert doc["status"] == "failed" and doc["error"]


def test_corrupted_docx(client, admin):
    assert upload(client, admin, "bad.docx", b"not a zip").status_code == 422


def test_document_without_text(client, admin):
    r = upload(client, admin, "blank.pdf", make_pdf([""]))
    assert r.status_code == 422 and r.json()["code"] == "no_text"


def test_empty_file(client, admin):
    assert upload(client, admin, "e.pdf", b"").status_code == 422


def test_duplicate_content_rejected(client, admin):
    data = make_pdf(["Leave policy. Employees receive 18 days of annual leave."])
    assert upload(client, admin, "leave.pdf", data).status_code == 200
    r = upload(client, admin, "copy-of-leave.pdf", data)
    assert r.status_code == 409 and r.json()["code"] == "duplicate_document"
    assert len(client.get("/api/documents", headers=admin).json()) == 1


def test_same_filename_needs_replace_and_replace_swaps_content(client, admin, loaded, fake):
    new = make_pdf(["Leave Policy. Employees receive 20 days of paid annual leave per year."])
    assert upload(client, admin, "leave.pdf", new).status_code == 409
    r = upload(client, admin, "leave.pdf", new, replace=True)
    assert r.status_code == 200
    docs = client.get("/api/documents", headers=admin).json()
    assert sorted(d["filename"] for d in docs) == ["leave.pdf", "wfh.docx"]  # old version removed
    assert client.app.state.services.store.count() == sum(d["chunk_count"] for d in docs)
    fake.reply = "20 days [S1]"
    body = client.post("/api/chat", json={"question": "How many days of annual leave do I get?"}).json()
    assert "20 days" in body["sources"][0]["snippet"] and all("18 days" not in s["snippet"] for s in body["sources"])


def test_delete_and_reindex(client, admin, loaded, fake):
    leave, wfh = loaded
    store = client.app.state.services.store
    total = store.count()
    assert client.delete(f"/api/documents/{wfh['id']}", headers=admin).status_code == 200
    assert store.count() == total - wfh["chunk_count"]
    r = client.post(f"/api/documents/{leave['id']}/reindex", headers=admin)
    assert r.status_code == 200 and r.json()["chunk_count"] == leave["chunk_count"]
    assert store.count() == leave["chunk_count"]  # no duplicates after re-index
    client.delete(f"/api/documents/{leave['id']}", headers=admin)
    assert store.count() == 0
    assert client.post("/api/chat", json={"question": "annual leave?"}).json()["category"] == "no_documents"
    assert client.delete("/api/documents/missing", headers=admin).status_code == 404


def test_embedding_failure_marks_document_failed_then_reindex_recovers(client, admin, fake):
    from app.errors import OllamaUnavailable
    fake.fail_embed = OllamaUnavailable("Cannot reach Ollama")
    r = upload(client, admin, "wfh.docx", make_docx([WFH]))
    assert r.status_code == 503
    doc = client.get("/api/documents", headers=admin).json()[0]
    assert doc["status"] == "failed" and "Ollama" in doc["error"]
    fake.fail_embed = None
    assert client.post(f"/api/documents/{doc['id']}/reindex", headers=admin).json()["status"] == "indexed"


def test_health(client):
    h = client.get("/api/health").json()
    assert h["status"] == "ok" and h["ollama"]["available"] and h["vector_store"]["available"]
