"""Central logging: console + rotating file, every line tagged with the request id."""
import logging
import logging.handlers
from contextvars import ContextVar

from app.config import Settings

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")
_configured = False


class _RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get()
        return True


def setup_logging(settings: Settings) -> None:
    global _configured
    if _configured:
        return
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s [%(request_id)s] %(name)s: %(message)s")
    root = logging.getLogger("app")
    root.setLevel(settings.log_level.upper())
    root.propagate = False
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    if settings.log_to_file:
        settings.log_path.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.handlers.RotatingFileHandler(
            settings.log_path / "app.log", maxBytes=5_000_000, backupCount=3, encoding="utf-8"))
    for h in handlers:
        h.setFormatter(fmt)
        h.addFilter(_RequestIdFilter())
        root.addHandler(h)
    _configured = True
