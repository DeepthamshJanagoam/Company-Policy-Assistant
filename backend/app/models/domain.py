from dataclasses import dataclass


@dataclass
class PageText:
    """Text of one page (PDF page, DOCX page) or one DOCX section when the
    DOCX has no page breaks. `page` is None when no page number is known."""

    page: int | None
    text: str
    section: str | None = None


@dataclass
class Chunk:
    text: str
    page: int | None
    section: str | None
    chunk_index: int


@dataclass
class RetrievedChunk:
    id: str
    text: str
    document_id: str
    filename: str
    page: int | None
    section: str | None
    chunk_index: int
    score: float  # cosine similarity, higher is better
