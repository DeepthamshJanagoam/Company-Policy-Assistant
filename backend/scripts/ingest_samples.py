"""Index every PDF/DOCX in a folder (default: sample_policies/) without using the web UI.
Usage (from backend/, venv active):  python -m scripts.ingest_samples [folder]
Files that are already indexed are skipped; changed files with the same name are replaced."""
import sys
from pathlib import Path

from app.config import BACKEND_DIR, get_settings
from app.container import build_services
from app.errors import AppError, DuplicateDocument


def main() -> int:
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else BACKEND_DIR / "sample_policies"
    svc = build_services(get_settings())
    files = sorted(p for p in folder.iterdir() if p.suffix.lower() in {".pdf", ".docx"})
    if not files:
        print(f"No PDF/DOCX files in {folder}")
        return 1
    failed = 0
    for f in files:
        try:
            try:
                d = svc.documents.upload(f.name, f.read_bytes(), replace=False)
            except DuplicateDocument as exc:
                if exc.code != "filename_exists":
                    print(f"skipped  {f.name}: {exc.message}")
                    continue
                d = svc.documents.upload(f.name, f.read_bytes(), replace=True)
            print(f"indexed  {f.name}: {d['chunk_count']} chunks, {d['page_count']} page(s)")
        except AppError as exc:
            failed += 1
            print(f"FAILED   {f.name}: {exc.message}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
