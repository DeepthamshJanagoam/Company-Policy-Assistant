"""Application errors. Each carries an HTTP status and a machine-readable code
so the frontend can show an understandable message."""


class AppError(Exception):
    status_code = 500
    code = "internal_error"

    def __init__(self, message: str, *, code: str | None = None, status_code: int | None = None,
                 headers: dict | None = None):
        super().__init__(message)
        self.message = message
        self.headers = headers or {}
        if code:
            self.code = code
        if status_code:
            self.status_code = status_code


class OllamaUnavailable(AppError):
    status_code = 503
    code = "ollama_unavailable"


class ModelNotInstalled(AppError):
    status_code = 503
    code = "model_not_installed"


class OllamaFailure(AppError):
    status_code = 502
    code = "ollama_error"


class VectorStoreError(AppError):
    status_code = 503
    code = "vector_store_unavailable"


class DocumentProcessingError(AppError):
    status_code = 422
    code = "document_processing_failed"


class InvalidFileType(AppError):
    status_code = 400
    code = "invalid_file_type"


class DuplicateDocument(AppError):
    status_code = 409
    code = "duplicate_document"


class NotFound(AppError):
    status_code = 404
    code = "not_found"


class Unauthorized(AppError):
    status_code = 401
    code = "unauthorized"


class BadRequest(AppError):
    status_code = 400
    code = "bad_request"


class RateLimited(AppError):
    status_code = 429
    code = "rate_limited"
