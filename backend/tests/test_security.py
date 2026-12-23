"""Phase 1: conversation isolation, startup checks, rate limiting, logging and error handling."""
import logging

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.container import build_services
from app.factory import create_app
from app.ratelimit import SlidingWindowLimiter
from tests.conftest import ADMIN_PW, CLIENT_A, CLIENT_B


def ask(c, q="hello policy", cid=None):
    return c.post("/api/chat", json={"question": q, "conversation_id": cid})


def second_client(client, cid=CLIENT_B):
    other = TestClient(client.app)
    other.headers.update({"X-Client-Id": cid})
    return other


# ---------------------------------------------------------- isolation
def test_conversations_are_private_per_client(client, fake, loaded):
    fake.reply = "18 days [S1]"
    cid = ask(client, "How many days of annual leave do I get?").json()["conversation_id"]
    b = second_client(client)
    assert b.get("/api/conversations").json() == []
    assert b.get(f"/api/conversations/{cid}").status_code == 404
    assert b.post(f"/api/conversations/{cid}/clear").status_code == 404
    assert b.delete(f"/api/conversations/{cid}").status_code == 404
    assert ask(b, "How many days of annual leave do I get?", cid).status_code == 404  # cannot continue A's chat
    b.delete("/api/conversations")  # B's delete-all must not touch A
    assert len(client.get("/api/conversations").json()) == 1
    assert len(client.get(f"/api/conversations/{cid}").json()["messages"]) == 2


def test_client_id_required_and_validated(client):
    bare = TestClient(client.app)
    for path in ("/api/conversations", "/api/chat"):
        r = bare.get(path) if path.endswith("s") else bare.post(path, json={"question": "x"})
        assert r.status_code == 400 and r.json()["code"] == "invalid_client_id"
    bad = TestClient(client.app)
    bad.headers.update({"X-Client-Id": "short"})
    assert bad.get("/api/conversations").status_code == 400


def test_stored_owner_is_a_hash_not_the_raw_client_id(client, settings):
    ask(client)
    import sqlite3
    owner = sqlite3.connect(settings.sqlite_file).execute("select owner_id from conversations").fetchone()[0]
    assert owner != CLIENT_A and len(owner) == 64


def test_legacy_database_is_migrated(tmp_path):
    import sqlite3
    path = tmp_path / "old.db"
    con = sqlite3.connect(path)
    con.executescript("CREATE TABLE conversations (id TEXT PRIMARY KEY, title TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);"
                      "INSERT INTO conversations VALUES ('c1','old chat','t','t');")
    con.commit(); con.close()
    from app.database.db import Database
    db = Database(path)
    assert db.list_conversations("anybody") == []  # legacy chats are not exposed to anyone
    assert db.get_conversation("c1", "legacy")["title"] == "old chat"


# ---------------------------------------------------------- startup checks
def _settings(tmp_path, **kw):
    base = dict(_env_file=None, chroma_dir=str(tmp_path / "c"), upload_dir=str(tmp_path / "u"),
                sqlite_path=str(tmp_path / "a.db"), log_to_file=False)
    return Settings(**{**base, **kw})


@pytest.mark.parametrize("kw", [
    dict(),  # all defaults
    dict(admin_password="change-me", auth_secret="x" * 40),
    dict(admin_password=ADMIN_PW, auth_secret="dev-secret-change-me"),
    dict(admin_password=ADMIN_PW, auth_secret="short"),
    dict(admin_password="short", auth_secret="x" * 40),
])
def test_refuses_to_start_with_insecure_settings(tmp_path, kw, fake):
    s = _settings(tmp_path, **kw)
    with pytest.raises(RuntimeError, match="insecure settings"):
        create_app(s, build_services(s, ollama=fake))


def test_strong_settings_start_and_dev_override_works(tmp_path, fake):
    ok = _settings(tmp_path, admin_password=ADMIN_PW, auth_secret="x" * 40)
    create_app(ok, build_services(ok, ollama=fake))
    dev = _settings(tmp_path, allow_insecure_defaults=True)
    create_app(dev, build_services(dev, ollama=fake))


# ---------------------------------------------------------- rate limiting
def test_sliding_window_limiter_with_fake_clock():
    t = [0.0]
    lim = SlidingWindowLimiter(2, 10, clock=lambda: t[0])
    assert lim.hit("k") == 0 and lim.hit("k") == 0
    assert lim.hit("k") > 0 and lim.hit("other") == 0
    t[0] = 11
    assert lim.hit("k") == 0  # window passed


def test_login_lockout_after_repeated_failures(client):
    bad = {"username": "admin", "password": "wrong"}
    for _ in range(5):
        assert client.post("/api/auth/login", json=bad).status_code == 401
    r = client.post("/api/auth/login", json=bad)
    assert r.status_code == 429 and int(r.headers["Retry-After"]) > 0 and r.json()["code"] == "rate_limited"
    # even the correct password is refused while locked out
    assert client.post("/api/auth/login", json={"username": "admin", "password": ADMIN_PW}).status_code == 429


def test_successful_login_clears_failure_count(client):
    for _ in range(4):
        client.post("/api/auth/login", json={"username": "admin", "password": "wrong"})
    assert client.post("/api/auth/login", json={"username": "admin", "password": ADMIN_PW}).status_code == 200
    for _ in range(4):
        assert client.post("/api/auth/login", json={"username": "admin", "password": "wrong"}).status_code == 401


def test_chat_rate_limit_per_client(settings, fake):
    s = settings.model_copy(update={"chat_per_minute_client": 3})
    app = create_app(s, build_services(s, ollama=fake))
    a = TestClient(app); a.headers.update({"X-Client-Id": CLIENT_A})
    b = TestClient(app); b.headers.update({"X-Client-Id": CLIENT_B})
    codes = [ask(a).status_code for _ in range(5)]
    assert codes[:3] == [200] * 3 and codes[3:] == [429, 429]
    assert ask(b).status_code == 200  # another employee is unaffected


# ---------------------------------------------------------- logging / errors
def test_unexpected_errors_return_safe_500_with_reference(client, caplog):
    app = client.app

    @app.get("/api/_boom")
    def boom():
        raise ValueError("secret internal detail /etc/passwd")

    app_logger = logging.getLogger("app")
    app_logger.addHandler(caplog.handler)
    try:
        r = client.get("/api/_boom")
    finally:
        app_logger.removeHandler(caplog.handler)
    body = r.json()
    assert r.status_code == 500 and body["code"] == "internal_error"
    assert "secret internal detail" not in r.text and "Traceback" not in r.text
    assert body["request_id"] == r.headers["X-Request-ID"]
    assert any("secret internal detail" in rec.getMessage() or (rec.exc_info and "secret internal detail" in str(rec.exc_info[1]))
               for rec in caplog.records)  # the details are in the log, not the response


def test_error_responses_and_logs_carry_request_id(client, caplog):
    logging.getLogger("app").addHandler(caplog.handler)
    caplog.set_level(logging.INFO, logger="app")
    try:
        r = client.get("/api/documents")  # 401
        ask(client)
    finally:
        logging.getLogger("app").removeHandler(caplog.handler)
    assert r.status_code == 401 and r.json()["request_id"] == r.headers["X-Request-ID"]
    messages = " ".join(rec.getMessage() for rec in caplog.records)
    assert "chat category=" in messages and "question_chars=" in messages
    assert "hello policy" not in messages  # question text is not logged by default


def test_admin_actions_are_logged(client, admin, caplog):
    from tests.conftest import make_pdf, upload
    logging.getLogger("app").addHandler(caplog.handler)
    caplog.set_level(logging.INFO, logger="app")
    try:
        upload(client, admin, "a.pdf", make_pdf(["Leave policy text about annual leave days."]))
    finally:
        logging.getLogger("app").removeHandler(caplog.handler)
    assert any("admin_action user=admin action=upload" in rec.getMessage() for rec in caplog.records)


def test_cors_allows_only_configured_origin_and_headers(client):
    r = client.options("/api/chat", headers={"Origin": "http://localhost:5173",
                                             "Access-Control-Request-Method": "POST",
                                             "Access-Control-Request-Headers": "x-client-id,content-type"})
    assert r.status_code == 200 and r.headers["access-control-allow-origin"] == "http://localhost:5173"
    evil = client.options("/api/chat", headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in evil.headers
