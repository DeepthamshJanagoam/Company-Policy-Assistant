"""Document extraction, chunking and ingestion (PDF + DOCX)."""
import hashlib
import re
import uuid
from pathlib import Path

import pymupdf
from docx import Document as DocxDocument
from docx.table import Table
from docx.text.paragraph import Paragraph

from app.config import Settings
from app.database.db import Database
from app.database.vector_store import VectorStore
from app.errors import (AppError, DocumentProcessingError, DuplicateDocument, InvalidFileType,
                        NotFound)
from app.models.domain import Chunk, PageText
from app.services.embedding_service import EmbeddingService

ALLOWED = {".pdf", ".docx"}
W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


# ---------------------------------------------------------------- extraction
def extract_pdf(path: Path) -> list[PageText]:
    try:
        doc = pymupdf.open(path)
    except Exception as exc:  # noqa: BLE001
        raise DocumentProcessingError("The PDF is corrupted or cannot be opened.", code="corrupted_document") from exc
    with doc:
        if doc.needs_pass:
            raise DocumentProcessingError("The PDF is password protected.", code="corrupted_document")
        return [PageText(page=i + 1, text=p.get_text("text")) for i, p in enumerate(doc)]


def extract_docx(path: Path) -> list[PageText]:
    """DOCX has no fixed pagination. Page numbers are only reported when the file
    contains page-break markers; otherwise text is grouped by heading and cited by section."""
    try:
        doc = DocxDocument(str(path))
    except Exception as exc:  # noqa: BLE001
        raise DocumentProcessingError("The DOCX file is corrupted or cannot be opened.", code="corrupted_document") from exc

    items: list[tuple[str, str | None, bool]] = []  # (text, heading_if_heading, starts_new_page)
    has_breaks = False
    for el in doc.element.body.iterchildren():
        if el.tag == f"{W_NS}p":
            para = Paragraph(el, doc)
            brk = bool(el.xpath('.//w:br[@w:type="page"]') or el.xpath(".//w:lastRenderedPageBreak"))
            has_breaks = has_breaks or brk
            style = (para.style.name if para.style is not None else "") or ""
            text = para.text.strip()
            is_heading = style.lower().startswith(("heading", "title")) and bool(text)
            items.append((text, text if is_heading else None, brk))
        elif el.tag == f"{W_NS}tbl":
            table = Table(el, doc)
            rows = [" | ".join(c.text.strip() for c in r.cells) for r in table.rows]
            items.append(("\n".join(rows), None, False))

    pages: list[PageText] = []
    cur: list[str] = []
    cur_section: str | None = None
    page_no = 1

    def flush(next_section_keep: bool = True):
        nonlocal cur, page_no
        text = "\n".join(t for t in cur if t)
        if text.strip():
            pages.append(PageText(page=page_no if has_breaks else None, text=text, section=cur_section))
        cur = []

    for text, heading, new_page in items:
        if has_breaks and new_page and cur:
            flush()
            page_no += 1
            cur_section = None
        elif not has_breaks and heading and cur:
            flush()
            cur_section = None
        if heading and cur_section is None:
            cur_section = heading
        cur.append(text)
    flush()
    return pages


def extract_pages(path: Path, ext: str) -> list[PageText]:
    return extract_pdf(path) if ext == ".pdf" else extract_docx(path)


# ------------------------------------------------------------------ chunking
_SPLIT = re.compile(r"(?<=[.!?;:])\s+|\n+")


def _units(text: str, size: int) -> list[str]:
    text = re.sub(r"[ \t]+", " ", text.replace("\r", ""))
    out: list[str] = []
    for u in _SPLIT.split(text):
        u = u.strip()
        while len(u) > size:  # hard split very long units
            cut = u.rfind(" ", 0, size)
            cut = cut if cut > size // 2 else size
            out.append(u[:cut].strip())
            u = u[cut:].strip()
        if u:
            out.append(u)
    return out


def chunk_pages(pages: list[PageText], size: int, overlap: int) -> list[Chunk]:
    """Chunks never cross page boundaries, so every chunk has an exact page reference."""
    if overlap >= size:
        raise ValueError("chunk_overlap must be smaller than chunk_size")
    chunks: list[Chunk] = []
    for page in pages:
        units = _units(page.text, size)
        cur: list[str] = []
        cur_len = 0
        fresh = 0  # units added since the last emitted chunk
        for u in units:
            if cur and cur_len + len(u) + 1 > size:
                chunks.append(Chunk(" ".join(cur), page.page, page.section, len(chunks)))
                tail: list[str] = []
                n = 0
                for prev in reversed(cur):  # carry overlap into the next chunk
                    if n + len(prev) > overlap:
                        break
                    tail.insert(0, prev)
                    n += len(prev) + 1
                cur, cur_len, fresh = tail, n, 0
            cur.append(u)
            cur_len += len(u) + 1
            fresh += 1
        if cur and fresh:
            chunks.append(Chunk(" ".join(cur), page.page, page.section, len(chunks)))
    return chunks


# ----------------------------------------------------------------- ingestion
class DocumentService:
    def __init__(self, settings: Settings, db: Database, store: VectorStore, embeddings: EmbeddingService):
        self.s, self.db, self.store, self.emb = settings, db, store, embeddings
        self.s.upload_path.mkdir(parents=True, exist_ok=True)

    def list(self) -> list[dict]:
        return self.db.list_documents()

    def _file_path(self, doc: dict) -> Path:
        return self.s.upload_path / doc["stored_name"]

    def upload(self, filename: str, content: bytes, replace: bool = False) -> dict:
        filename = Path(filename or "").name
        ext = Path(filename).suffix.lower()
        if ext not in ALLOWED:
            raise InvalidFileType("Only PDF (.pdf) and Word (.docx) files are supported.")
        if not content:
            raise DocumentProcessingError("The uploaded file is empty.", code="empty_document")
        if len(content) > self.s.max_upload_mb * 1024 * 1024:
            raise InvalidFileType(f"File is larger than {self.s.max_upload_mb} MB.", code="file_too_large", status_code=413)

        file_hash = hashlib.sha256(content).hexdigest()
        dup = self.db.find_active_by_hash(file_hash)
        if dup:
            raise DuplicateDocument(f"This exact file is already uploaded as '{dup['filename']}'.")
        existing = [d for d in self.db.find_by_filename(filename)]
        if existing and not replace:
            raise DuplicateDocument(
                f"A document named '{filename}' already exists. Upload with replace enabled to overwrite it.",
                code="filename_exists",
            )

        stored_name = f"{uuid.uuid4().hex}{ext}"
        (self.s.upload_path / stored_name).write_bytes(content)
        doc = self.db.create_document(filename, stored_name, file_hash, len(content))
        try:
            self._index(doc)
        except Exception:
            raise  # record stays with status 'failed' and the error message
        for old in existing:  # replacement succeeded: remove the previous version
            self.delete(old["id"])
        return self.db.get_document(doc["id"])

    def _index(self, doc: dict) -> None:
        """Extract -> chunk -> embed -> store. Marks the record failed on any error."""
        path = self._file_path(doc)
        ext = path.suffix.lower()
        try:
            pages = extract_pages(path, ext)
            pages = [p for p in pages if p.text and p.text.strip()]
            if not pages:
                raise DocumentProcessingError(
                    "No extractable text found. Scanned/image-only documents are not supported (no OCR).",
                    code="no_text",
                )
            chunks = chunk_pages(pages, self.s.chunk_size, self.s.chunk_overlap)
            vectors = self.emb.embed_documents([c.text for c in chunks])
            self.store.delete_document(doc["id"])
            self.store.add_chunks(doc["id"], doc["filename"], chunks, vectors)
        except Exception as exc:
            msg = exc.message if isinstance(exc, AppError) else f"Unexpected error: {exc}"
            self.db.update_document(doc["id"], status="failed", error=msg, chunk_count=0)
            if isinstance(exc, AppError):
                raise
            raise DocumentProcessingError(msg) from exc
        self.db.update_document(
            doc["id"], status="indexed", error=None, chunk_count=len(chunks), page_count=len(pages)
        )

    def reindex(self, doc_id: str) -> dict:
        doc = self.db.get_document(doc_id)
        if not doc:
            raise NotFound("Document not found.")
        if not self._file_path(doc).exists():
            self.db.update_document(doc_id, status="failed", error="Stored file is missing; upload it again.")
            raise DocumentProcessingError("Stored file is missing; upload the document again.", code="file_missing")
        self.db.update_document(doc_id, status="processing", error=None)
        self.store.delete_document(doc_id)
        self._index(doc)
        return self.db.get_document(doc_id)

    def delete(self, doc_id: str) -> None:
        doc = self.db.get_document(doc_id)
        if not doc:
            raise NotFound("Document not found.")
        self.store.delete_document(doc_id)
        self._file_path(doc).unlink(missing_ok=True)
        self.db.delete_document(doc_id)
