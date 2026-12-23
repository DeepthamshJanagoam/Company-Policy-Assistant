"""Minimal signed-token admin auth for the LOCAL PROTOTYPE ONLY.
Not production grade: single shared admin account from environment variables, no rate limiting,
no password hashing, no token revocation. Replace with real SSO/identity management before real use."""
import base64
import hashlib
import hmac
import json
import time

import re

from fastapi import Header, Request

from app.errors import BadRequest, RateLimited, Unauthorized


def _sign(secret: str, payload: str) -> str:
    return hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()


def create_token(secret: str, username: str, ttl_seconds: int) -> str:
    payload = base64.urlsafe_b64encode(json.dumps({"u": username, "exp": int(time.time()) + ttl_seconds}).encode()).decode()
    return f"{payload}.{_sign(secret, payload)}"


def verify_token(secret: str, token: str) -> str | None:
    try:
        payload, sig = token.split(".", 1)
        if not hmac.compare_digest(sig, _sign(secret, payload)):
            return None
        data = json.loads(base64.urlsafe_b64decode(payload.encode()))
        return data["u"] if data["exp"] > time.time() else None
    except Exception:  # noqa: BLE001
        return None


def check_credentials(settings, username: str, password: str) -> bool:
    ok_u = hmac.compare_digest(username.encode(), settings.admin_username.encode())
    ok_p = hmac.compare_digest(password.encode(), settings.admin_password.encode())
    return ok_u and ok_p


def get_services(request: Request):
    return request.app.state.services


def require_admin(request: Request, authorization: str | None = Header(default=None)) -> str:
    settings = request.app.state.services.settings
    if not authorization or not authorization.lower().startswith("bearer "):
        raise Unauthorized("Administrator login required.")
    user = verify_token(settings.auth_secret, authorization[7:].strip())
    if not user:
        raise Unauthorized("Your admin session is invalid or has expired. Please log in again.")
    return user


_CLIENT_ID = re.compile(r"^[A-Za-z0-9_-]{22,64}$")


def get_owner_id(x_client_id: str | None = Header(default=None)) -> str:
    """Conversations belong to the browser that created them. The random client id (generated in the
    browser, sent as X-Client-Id) acts as a private key; only its SHA-256 is stored. This keeps one
    employee's chats away from another's, but it is NOT user authentication: real SSO is a later phase."""
    if not x_client_id or not _CLIENT_ID.match(x_client_id):
        raise BadRequest("Missing or invalid client id. Reload the page and try again.", code="invalid_client_id")
    return hashlib.sha256(x_client_id.encode()).hexdigest()


def client_ip(request: Request) -> str:
    if request.app.state.services.settings.trust_proxy_headers:
        fwd = request.headers.get("x-forwarded-for")
        if fwd:
            return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def enforce(limiter, key: str, message: str) -> None:
    wait = limiter.hit(key)
    if wait:
        raise RateLimited(f"{message} Please wait {wait} seconds and try again.",
                          headers={"Retry-After": str(wait)})
