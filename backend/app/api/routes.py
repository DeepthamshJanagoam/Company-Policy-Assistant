import logging
import time

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile

from app.errors import NotFound, Unauthorized, InvalidFileType, RateLimited
from app.schemas.api import (ChatRequest, ChatResponse, ConversationDetail, ConversationOut, DocumentOut,
                             LoginRequest, MessageOut, TokenOut)
from app.security import (check_credentials, client_ip, create_token, enforce, get_owner_id, get_services,
                          require_admin)

router = APIRouter(prefix="/api")
log = logging.getLogger("app.api")


# ------------------------------------------------------------------ health
@router.get("/health")
def health(svc=Depends(get_services)):
    s = svc.settings
    info = {"backend": "ok", "ollama": {"available": False, "base_url": s.ollama_base_url},
            "models": {}, "vector_store": {"available": False, "chunk_count": None}}
    version = svc.ollama.ping()
    if version is not None:
        info["ollama"].update(available=True, version=version.get("version"))
        try:
            installed = svc.ollama.list_models()
        except Exception:  # noqa: BLE001
            installed = []
        for key, name in (("chat", s.ollama_chat_model), ("embedding", s.ollama_embed_model)):
            info["models"][key] = {"name": name, "installed": svc.ollama.has_model(name, installed)}
    else:
        for key, name in (("chat", s.ollama_chat_model), ("embedding", s.ollama_embed_model)):
            info["models"][key] = {"name": name, "installed": None}
    if svc.store.ping():
        info["vector_store"] = {"available": True, "chunk_count": svc.store.count()}
    info["documents"] = {"indexed": sum(1 for d in svc.db.list_documents() if d["status"] == "indexed")}
    ok = (info["ollama"]["available"] and all(m["installed"] for m in info["models"].values())
          and info["vector_store"]["available"])
    info["status"] = "ok" if ok else "degraded"
    return info


# -------------------------------------------------------------------- auth
@router.post("/auth/login", response_model=TokenOut)
def login(body: LoginRequest, request: Request, svc=Depends(get_services)):
    s = svc.settings
    lim = svc.limiters.login_failures
    keys = (f"ip:{client_ip(request)}", f"user:{body.username.strip().lower()}")
    wait = max(lim.retry_after(k) for k in keys)
    if wait:  # locked out: even a correct password is refused until the window passes
        log.warning("login blocked (too many failures) user=%s ip=%s", body.username, client_ip(request))
        raise RateLimited(f"Too many failed login attempts. Please wait {wait // 60 + 1} minute(s) and try again.",
                          headers={"Retry-After": str(wait)})
    if not check_credentials(s, body.username, body.password):
        for k in keys:
            lim.add(k)
        log.warning("login failed user=%s ip=%s", body.username, client_ip(request))
        raise Unauthorized("Incorrect username or password.", code="invalid_credentials")
    for k in keys:
        lim.reset(k)
    log.info("admin login user=%s ip=%s", body.username, client_ip(request))
    ttl = s.token_ttl_hours * 3600
    return TokenOut(token=create_token(s.auth_secret, body.username, ttl), username=body.username, expires_in_seconds=ttl)


@router.get("/auth/me")
def me(user: str = Depends(require_admin)):
    return {"username": user}


# -------------------------------------------------------------------- chat
@router.post("/chat", response_model=ChatResponse)
def chat(body: ChatRequest, request: Request, owner: str = Depends(get_owner_id), svc=Depends(get_services)):
    enforce(svc.limiters.chat_client, owner, "You are sending questions too quickly.")
    enforce(svc.limiters.chat_ip, client_ip(request), "Too many requests from this network.")
    cfg = svc.settings
    if len(body.question) > cfg.max_question_chars:
        raise InvalidFileType(f"Question is too long (max {cfg.max_question_chars} characters).",
                              code="question_too_long", status_code=422)
    conv = svc.db.get_conversation(body.conversation_id, owner) if body.conversation_id else None
    if body.conversation_id and not conv:
        raise NotFound("Conversation not found.")
    history = svc.db.get_messages(conv["id"], limit=cfg.history_turns * 2) if conv else []
    t0 = time.perf_counter()
    result = svc.rag.answer(body.question, history)  # may raise; nothing is stored on failure
    ms = int((time.perf_counter() - t0) * 1000)
    log.info("chat category=%s top_score=%s sources=%d answer_ms=%d question_chars=%d%s",
             result.category, None if result.top_score is None else round(result.top_score, 3),
             len(result.sources), ms, len(body.question),
             f" question={body.question!r}" if cfg.log_questions else "")
    if not conv:
        conv = svc.db.create_conversation(body.question, owner)
    svc.db.add_message(conv["id"], "user", body.question)
    mid = svc.db.add_message(conv["id"], "assistant", result.answer, result.category, result.sources)
    return ChatResponse(conversation_id=conv["id"], message_id=mid, answer=result.answer,
                        category=result.category, sources=result.sources, top_score=result.top_score)


# ----------------------------------------------------------- conversations
# Every route is scoped to the caller's own conversations (see security.get_owner_id).
@router.get("/conversations", response_model=list[ConversationOut])
def list_conversations(owner: str = Depends(get_owner_id), svc=Depends(get_services)):
    return svc.db.list_conversations(owner)


@router.post("/conversations", response_model=ConversationOut)
def new_conversation(owner: str = Depends(get_owner_id), svc=Depends(get_services)):
    return svc.db.create_conversation("New chat", owner)


@router.delete("/conversations")
def clear_all_conversations(owner: str = Depends(get_owner_id), svc=Depends(get_services)):
    svc.db.delete_all_conversations(owner)  # only the caller's own history
    return {"ok": True}


@router.get("/conversations/{cid}", response_model=ConversationDetail)
def get_conversation(cid: str, owner: str = Depends(get_owner_id), svc=Depends(get_services)):
    conv = svc.db.get_conversation(cid, owner)
    if not conv:
        raise NotFound("Conversation not found.")
    return {**conv, "messages": [MessageOut(**m) for m in svc.db.get_messages(cid)]}


@router.post("/conversations/{cid}/clear")
def clear_conversation(cid: str, owner: str = Depends(get_owner_id), svc=Depends(get_services)):
    if not svc.db.get_conversation(cid, owner):
        raise NotFound("Conversation not found.")
    svc.db.clear_messages(cid, owner)
    return {"ok": True}


@router.delete("/conversations/{cid}")
def delete_conversation(cid: str, owner: str = Depends(get_owner_id), svc=Depends(get_services)):
    if not svc.db.get_conversation(cid, owner):
        raise NotFound("Conversation not found.")
    svc.db.delete_conversation(cid, owner)
    return {"ok": True}


# --------------------------------------------------------------- documents
def _admin_limited(user: str = Depends(require_admin), svc=Depends(get_services)) -> str:
    enforce(svc.limiters.admin, f"admin:{user}", "Too many admin requests.")
    return user


@router.get("/documents", response_model=list[DocumentOut])
def list_documents(user: str = Depends(_admin_limited), svc=Depends(get_services)):
    return svc.documents.list()


@router.post("/documents/upload", response_model=DocumentOut)
def upload_document(file: UploadFile = File(...), replace: bool = Form(False),
                    user: str = Depends(_admin_limited), svc=Depends(get_services)):
    limit = svc.settings.max_upload_mb * 1024 * 1024
    content = file.file.read(limit + 1)
    try:
        doc = svc.documents.upload(file.filename or "", content, replace=replace)
    except Exception as exc:
        log.warning("admin_action user=%s action=upload filename=%r result=failed (%s)", user, file.filename, exc)
        raise
    log.info("admin_action user=%s action=upload filename=%r doc=%s replace=%s chunks=%s",
             user, doc["filename"], doc["id"], replace, doc["chunk_count"])
    return doc


@router.delete("/documents/{document_id}")
def delete_document(document_id: str, user: str = Depends(_admin_limited), svc=Depends(get_services)):
    svc.documents.delete(document_id)
    log.info("admin_action user=%s action=delete doc=%s", user, document_id)
    return {"ok": True}


@router.post("/documents/{document_id}/reindex", response_model=DocumentOut)
def reindex_document(document_id: str, user: str = Depends(_admin_limited), svc=Depends(get_services)):
    doc = svc.documents.reindex(document_id)
    log.info("admin_action user=%s action=reindex doc=%s chunks=%s", user, document_id, doc["chunk_count"])
    return doc
