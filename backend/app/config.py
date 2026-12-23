from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
WEAK_PASSWORDS = {"", "change-me", "changeme", "admin", "password", "pw", "12345678"}
DEFAULT_SECRETS = {"dev-secret-change-me", "replace-with-a-long-random-string", "change-me", ""}


class Settings(BaseSettings):
    """All settings come from environment variables or backend/.env."""

    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    # Ollama
    ollama_base_url: str = "http://localhost:11434"
    ollama_chat_model: str = "gemma4:e2b"
    ollama_embed_model: str = "nomic-embed-text"
    ollama_timeout_seconds: float = 300.0
    ollama_num_ctx: int = 4096  # keeps VRAM use low on an 8 GB GPU
    ollama_keep_alive: str = "10m"
    ollama_temperature: float = 0.1

    # Storage (relative paths are resolved against the backend/ directory)
    chroma_dir: str = "data/chroma"
    upload_dir: str = "data/uploads"
    sqlite_path: str = "data/app.db"

    # RAG
    chunk_size: int = 900
    chunk_overlap: int = 150
    retrieval_top_k: int = 5
    similarity_threshold: float = 0.55  # below this a chunk is not "relevant"
    out_of_domain_threshold: float = 0.50  # best score below this => unrelated question
    relative_margin: float = 0.10  # drop chunks this far below the best chunk
    history_turns: int = 3
    max_question_chars: int = 1500
    max_upload_mb: int = 20

    # Local prototype admin auth (NOT production grade)
    admin_username: str = "admin"
    admin_password: str = "change-me"
    auth_secret: str = "dev-secret-change-me"
    token_ttl_hours: int = 8

    allow_insecure_defaults: bool = False  # dev escape hatch; never enable on a shared machine

    # Rate limits (in-memory, per backend process)
    login_max_failures: int = 5
    login_window_seconds: int = 900
    chat_per_minute_client: int = 15
    chat_per_minute_ip: int = 60
    admin_per_minute: int = 60
    trust_proxy_headers: bool = False  # only behind a reverse proxy you control

    # Logging
    log_dir: str = "data/logs"
    log_level: str = "INFO"
    log_to_file: bool = True
    log_questions: bool = False  # question text can be sensitive; off by default

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    def resolve(self, p: str) -> Path:
        path = Path(p)
        return path if path.is_absolute() else (BACKEND_DIR / path)

    @property
    def chroma_path(self) -> Path:
        return self.resolve(self.chroma_dir)

    @property
    def upload_path(self) -> Path:
        return self.resolve(self.upload_dir)

    @property
    def sqlite_file(self) -> Path:
        return self.resolve(self.sqlite_path)

    @property
    def log_path(self) -> Path:
        return self.resolve(self.log_dir)

    def security_problems(self) -> list[str]:
        """Settings that are unsafe for any shared use. Checked at startup."""
        problems = []
        if self.admin_password.strip().lower() in WEAK_PASSWORDS or len(self.admin_password) < 8:
            problems.append("ADMIN_PASSWORD is empty, too short (<8) or a well-known default.")
        if self.auth_secret in DEFAULT_SECRETS or len(self.auth_secret) < 16:
            problems.append("AUTH_SECRET is a default value or shorter than 16 characters.")
        return problems

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
