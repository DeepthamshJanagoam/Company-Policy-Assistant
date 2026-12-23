"""Show retrieval similarity scores for a question, WITHOUT calling the LLM. Use it to tune
SIMILARITY_THRESHOLD and OUT_OF_DOMAIN_THRESHOLD in .env for your real documents.
Usage:  python -m scripts.probe "How many sick days do I get?" "Who won the world cup?" """
import sys

from app.config import get_settings
from app.container import build_services


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    s = get_settings()
    svc = build_services(s)
    print(f"similarity_threshold={s.similarity_threshold}  out_of_domain_threshold={s.out_of_domain_threshold}  top_k={s.retrieval_top_k}\n")
    for q in sys.argv[1:]:
        hits = svc.store.query(svc.embeddings.embed_query(q), s.retrieval_top_k)
        print(f"Q: {q}")
        for h in sorted(hits, key=lambda h: -h.score):
            loc = f"p.{h.page}" if h.page else (h.section or "-")
            print(f"   {h.score:.3f}  {h.filename} {loc}: {h.text[:70]!r}")
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
