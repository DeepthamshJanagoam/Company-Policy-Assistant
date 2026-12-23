import logging
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import router
from app.config import Settings, get_settings
from app.container import Services, build_services
from app.errors import AppError
from app.logging_config import request_id_var, setup_logging

log = logging.getLogger("app.http")


def check_startup_security(settings: Settings) -> None:
    problems = settings.security_problems()
    if not problems:
        return
    if settings.allow_insecure_defaults:
        logging.getLogger("app.security").warning(
            "INSECURE SETTINGS ALLOWED (ALLOW_INSECURE_DEFAULTS=true): %s", " ".join(problems))
        return
    raise RuntimeError(
        "Refusing to start with insecure settings:\n  - " + "\n  - ".join(problems) +
        "\nEdit backend/.env and set a strong ADMIN_PASSWORD and a long random AUTH_SECRET.\n"
        'Generate a secret with:  python -c "import secrets; print(secrets.token_urlsafe(48))"\n'
        "(For throwaway local experiments only you may set ALLOW_INSECURE_DEFAULTS=true.)")


def create_app(settings: Settings | None = None, services: Services | None = None) -> FastAPI:
    settings = settings or get_settings()
    setup_logging(settings)
    check_startup_security(settings)
    app = FastAPI(title="Company Policy Assistant", version="1.1.0")
    app.state.services = services or build_services(settings)
    app.add_middleware(
        CORSMiddleware, allow_origins=settings.cors_list,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Client-Id"],
        expose_headers=["X-Request-ID", "Retry-After"],
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        rid = uuid.uuid4().hex[:10]
        token = request_id_var.set(rid)
        start = time.perf_counter()
        try:
            try:
                response = await call_next(request)
            except Exception:  # catch-all: never leak a stack trace to the client
                log.exception("Unhandled error on %s %s", request.method, request.url.path)
                response = JSONResponse(status_code=500, content={
                    "detail": f"Something went wrong on the server. Please try again, and if it keeps "
                              f"happening contact the administrator with reference {rid}.",
                    "code": "internal_error", "request_id": rid})
            ms = int((time.perf_counter() - start) * 1000)
            response.headers["X-Request-ID"] = rid
            if request.url.path != "/api/health":
                log.info("%s %s -> %s in %d ms", request.method, request.url.path, response.status_code, ms)
            return response
        finally:
            request_id_var.reset(token)

    @app.exception_handler(AppError)
    async def app_error(_: Request, exc: AppError):
        level = logging.WARNING if exc.status_code >= 500 or exc.status_code == 429 else logging.INFO
        log.log(level, "%s: %s", exc.code, exc.message)
        return JSONResponse(status_code=exc.status_code, headers=exc.headers,
                            content={"detail": exc.message, "code": exc.code, "request_id": request_id_var.get()})

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError):
        fields = {str(e["loc"][-1]) for e in exc.errors()}
        msg = "Please enter a question." if "question" in fields else "Invalid request: " + ", ".join(sorted(fields))
        return JSONResponse(status_code=422, content={"detail": msg, "code": "validation_error",
                                                      "request_id": request_id_var.get()})

    app.include_router(router)
    return app
