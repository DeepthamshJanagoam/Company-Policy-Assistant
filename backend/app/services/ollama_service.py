"""Client for the local Ollama HTTP API (chat + embeddings)."""
import re

import httpx

from app.config import Settings
from app.errors import ModelNotInstalled, OllamaFailure, OllamaUnavailable


def _norm(name: str) -> str:
    return name if ":" in name else f"{name}:latest"


class OllamaService:
    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None):
        self.s = settings
        self._transport = transport

    def _client(self, timeout: float | None = None) -> httpx.Client:
        return httpx.Client(
            base_url=self.s.ollama_base_url,
            timeout=timeout or self.s.ollama_timeout_seconds,
            transport=self._transport,
        )

    def _request(self, method: str, path: str, model: str | None = None, timeout=None, **kw) -> dict:
        try:
            with self._client(timeout) as c:
                r = c.request(method, path, **kw)
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            raise OllamaUnavailable(
                f"Cannot reach Ollama at {self.s.ollama_base_url}. Start Ollama and try again."
            ) from exc
        except httpx.TimeoutException as exc:
            raise OllamaFailure("Ollama took too long to respond. The model may still be loading; try again.") from exc
        except httpx.HTTPError as exc:
            raise OllamaFailure(f"Ollama request failed: {exc}") from exc
        if r.status_code == 404 and model:
            raise ModelNotInstalled(
                f"Model '{model}' is not installed in Ollama. Install it with: ollama pull {model}"
            )
        if r.status_code >= 400:
            detail = r.text[:300]
            raise OllamaFailure(f"Ollama returned HTTP {r.status_code}: {detail}")
        return r.json()

    def ping(self) -> dict | None:
        try:
            return self._request("GET", "/api/version", timeout=3)
        except Exception:  # noqa: BLE001
            return None

    def list_models(self) -> list[str]:
        data = self._request("GET", "/api/tags", timeout=5)
        return [m.get("name", "") for m in data.get("models", [])]

    def has_model(self, name: str, installed: list[str] | None = None) -> bool:
        installed = installed if installed is not None else self.list_models()
        return _norm(name) in {_norm(n) for n in installed}

    def embed(self, texts: list[str], batch_size: int = 16) -> list[list[float]]:
        out: list[list[float]] = []
        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            data = self._request(
                "POST", "/api/embed", model=self.s.ollama_embed_model,
                json={"model": self.s.ollama_embed_model, "input": batch, "keep_alive": self.s.ollama_keep_alive},
            )
            embs = data.get("embeddings")
            if not embs or len(embs) != len(batch):
                raise OllamaFailure("Ollama returned an unexpected embedding response.")
            out.extend(embs)
        return out

    def chat(self, messages: list[dict]) -> str:
        data = self._request(
            "POST", "/api/chat", model=self.s.ollama_chat_model,
            json={
                "model": self.s.ollama_chat_model,
                "messages": messages,
                "stream": False,
                "keep_alive": self.s.ollama_keep_alive,
                "options": {"temperature": self.s.ollama_temperature, "num_ctx": self.s.ollama_num_ctx},
            },
        )
        text = (data.get("message") or {}).get("content", "")
        text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
        if not text:
            raise OllamaFailure("The model returned an empty response.")
        return text
