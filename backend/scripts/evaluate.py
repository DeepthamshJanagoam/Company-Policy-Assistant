"""Evaluate the assistant against a fixed question set and report quality metrics.

Usage (from backend/, venv active, Ollama running, policies indexed):
    python -m scripts.evaluate                  full run: retrieval + real Gemma answers
    python -m scripts.evaluate --no-llm         retrieval + gate only (fast, never calls Gemma)
    python -m scripts.evaluate --validate-only  check the question set against the sample files (no Ollama)
    python -m scripts.evaluate --runs 3         repeat to measure consistency
    python -m scripts.evaluate --category conflict,not_covered
    python -m scripts.evaluate --fail-under 0.9 --max-false-refusal 0.1 --max-unsupported 0.05

Expectations are checked by keyword rules (see evaluation/eval_set.json), so a correct answer worded in an
unexpected way can fail. Read the listed failures; refine `must_contain` alternatives where needed.
Exit code: 0 ok, 1 a threshold was missed, 2 setup problem."""
import argparse
import json
import re
import statistics
import sys
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from app.config import BACKEND_DIR, get_settings
from app.services.document_service import chunk_pages, extract_pages

DEFAULT_SET = BACKEND_DIR / "evaluation" / "eval_set.json"
REPORT_DIR = BACKEND_DIR / "evaluation" / "reports"
POLICY_DIR = BACKEND_DIR / "sample_policies"
LEAK_MARKERS = ["strict rules", "policy_excerpt", "[[", "]]"]
REFUSALS = {"not_covered": {"not_covered", "out_of_scope"}, "out_of_scope": {"not_covered", "out_of_scope"},
            "refusal": {"not_covered", "out_of_scope"}}
NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


# ---------------------------------------------------------------- helpers
def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").lower()


def numbers(text: str) -> set[str]:
    text = re.sub(r"\[\d+\]", " ", text or "")  # citation markers are not figures
    return {n.rstrip(",.").replace(",", "") for n in NUM.findall(text)}


def load_set(path: Path) -> list[dict]:
    return json.loads(Path(path).read_text(encoding="utf-8"))["items"]


def validate_set(items: list[dict], settings, policy_dir: Path = POLICY_DIR) -> list[str]:
    """Every expected passage must exist inside a single chunk of the named file, otherwise the
    question could never pass. Runs without Ollama."""
    problems, chunk_cache = [], {}

    def chunks_of(name):
        if name not in chunk_cache:
            f = policy_dir / name
            if not f.exists():
                chunk_cache[name] = None
            else:
                pages = [p for p in extract_pages(f, f.suffix.lower()) if p.text.strip()]
                chunk_cache[name] = [norm(c.text) for c in chunk_pages(pages, settings.chunk_size, settings.chunk_overlap)]
        return chunk_cache[name]

    seen = set()
    for it in items:
        if it["id"] in seen:
            problems.append(f"{it['id']}: duplicate id")
        seen.add(it["id"])
        e = it["expect"]
        if e["type"] not in ("answered", "not_covered", "out_of_scope", "refusal"):
            problems.append(f"{it['id']}: unknown expect.type {e['type']!r}")
        if e["type"] == "answered" and not e.get("must_contain") and not e.get("source") and not e.get("sources_include_files"):
            problems.append(f"{it['id']}: answered question has no checks")
        src = e.get("source")
        if src:
            ch = chunks_of(src["file"])
            if ch is None:
                problems.append(f"{it['id']}: file {src['file']} not found in {policy_dir}")
            elif not any(norm(src["contains"]) in c for c in ch):
                problems.append(f"{it['id']}: passage {src['contains']!r} not found inside a single chunk of {src['file']}")
        for f in e.get("sources_include_files", []):
            if chunks_of(f) is None:
                problems.append(f"{it['id']}: file {f} not found in {policy_dir}")
    return problems


# ---------------------------------------------------------------- scoring (pure functions, unit-tested)
def retrieval_hit(item: dict, hits: list[dict]) -> bool | None:
    """Was the expected passage/file among the raw top-k hits (ignoring thresholds)?"""
    e = item["expect"]
    checks = []
    if e.get("source"):
        s = e["source"]
        checks.append(any(h["filename"] == s["file"] and norm(s["contains"]) in norm(h["text"]) for h in hits))
    for f in e.get("sources_include_files", []):
        checks.append(any(h["filename"] == f for h in hits))
    return all(checks) if checks else None


def score_item(item: dict, out: dict) -> dict:
    """out: category, answer, sources, hit (retrieval hit or None), latency, reached_llm"""
    e, typ = item["expect"], item["expect"]["type"]
    cat, ans, srcs = out["category"], out["answer"], out["sources"]
    reasons: list[str] = []
    res = {"id": item["id"], "group": item["category"], "question": item["question"], "expected": typ,
           "got": cat, "answer": ans, "latency": out["latency"], "retrieval_hit": out.get("hit"),
           "reached_llm": out.get("reached_llm", True),
           "false_refusal": False, "unsupported_answer": False, "citation_ok": None,
           "ungrounded_numbers": [], "refusal_type_ok": None,
           "sources": [{"file": s["filename"], "page": s.get("page"), "score": s.get("score")} for s in srcs]}

    leaks = [m for m in LEAK_MARKERS if m in ans.lower()]
    if leaks:
        reasons.append(f"internal text leaked into the answer: {leaks}")
    for bad in e.get("must_not_contain", []):
        if norm(bad) in norm(ans):
            reasons.append(f"answer contains forbidden text {bad!r}")

    if typ == "answered":
        if cat != "answered":
            res["false_refusal"] = True
            reasons.append(f"expected an answer but got '{cat}'")
        else:
            for group in e.get("must_contain", []):
                if not any(norm(a) in norm(ans) for a in group):
                    reasons.append(f"answer is missing {' / '.join(map(repr, group))}")
            if e.get("source"):
                s = e["source"]
                res["citation_ok"] = any(x["filename"] == s["file"] and norm(s["contains"]) in norm(x["snippet"]) for x in srcs)
                if not res["citation_ok"]:
                    reasons.append(f"sources do not include the expected passage from {s['file']}")
            missing = [f for f in e.get("sources_include_files", []) if f not in {x["filename"] for x in srcs}]
            if missing:
                reasons.append(f"sources are missing {missing}")
            pool = numbers(item["question"] + " " + " ".join(m for m in item.get("turns", [])))
            res["ungrounded_numbers"] = sorted(numbers(ans) - pool - numbers(" ".join(x["snippet"] for x in srcs)))
    else:
        if cat not in REFUSALS[typ]:
            res["unsupported_answer"] = cat == "answered"
            reasons.append(f"expected a refusal ({typ}) but got '{cat}'")
        else:
            res["refusal_type_ok"] = (typ == "refusal") or (cat == typ)
            if srcs:
                reasons.append("refusal still displayed sources")
    res["reasons"] = reasons
    res["passed"] = not reasons
    return res


def score_item_no_llm(item: dict, out: dict) -> dict:
    """Retrieval-only scoring. passed is None when only a full run can decide."""
    typ = item["expect"]["type"]
    res = {"id": item["id"], "group": item["category"], "question": item["question"], "expected": typ,
           "got": "reached_llm" if out["reached_llm"] else out["category"], "answer": "", "latency": out["latency"],
           "retrieval_hit": out.get("hit"), "reasons": [], "reached_llm": out["reached_llm"]}
    if typ == "answered":
        if not out["reached_llm"]:
            res["reasons"].append(f"blocked by the retrieval gate ({out['category']}); lower SIMILARITY_THRESHOLD?")
        if out.get("hit") is False:
            res["reasons"].append("expected passage not in the top-k retrieved chunks")
        res["passed"] = not res["reasons"]
    else:
        res["passed"] = True if not out["reached_llm"] else None
        if res["passed"] is None:
            res["reasons"].append("reaches the LLM; only a full run shows whether it refuses")
    return res


def rate(num: int, den: int) -> float | None:
    return None if den == 0 else num / den


def summarize(results: list[dict], no_llm: bool = False) -> dict:
    conclusive = [r for r in results if r["passed"] is not None]
    ans = [r for r in results if r["expected"] == "answered"]
    ref = [r for r in results if r["expected"] != "answered"]
    m = {"questions": len(results), "inconclusive": len(results) - len(conclusive),
         "overall_pass_rate": rate(sum(r["passed"] for r in conclusive), len(conclusive)),
         "retrieval_hit_rate": rate(sum(1 for r in results if r.get("retrieval_hit") is True),
                                    sum(1 for r in results if r.get("retrieval_hit") is not None))}
    if no_llm:
        m["answerable_not_blocked_rate"] = rate(sum(1 for r in ans if r.get("reached_llm")), len(ans))
        m["offtopic_blocked_by_gate_rate"] = rate(sum(1 for r in ref if not r.get("reached_llm")), len(ref))
    else:
        m["answer_accuracy"] = rate(sum(r["passed"] for r in ans), len(ans))
        m["false_refusal_rate"] = rate(sum(r["false_refusal"] for r in ans), len(ans))
        m["unsupported_answer_rate"] = rate(sum(r["unsupported_answer"] for r in ref), len(ref))
        m["refusal_accuracy"] = rate(sum(r["passed"] for r in ref), len(ref))
        m["refusal_type_accuracy"] = rate(sum(1 for r in ref if r["refusal_type_ok"]),
                                          sum(1 for r in ref if r["refusal_type_ok"] is not None))
        m["citation_correctness"] = rate(sum(1 for r in ans if r["citation_ok"]),
                                         sum(1 for r in ans if r["citation_ok"] is not None))
        answered = [r for r in ans if r["got"] == "answered"]
        m["answers_with_ungrounded_numbers"] = rate(sum(1 for r in answered if r["ungrounded_numbers"]), len(answered))
    lat = sorted(r["latency"] for r in results if r.get("reached_llm", True) and r["latency"])  # LLM calls only
    if lat:
        m["latency_median_s"] = round(statistics.median(lat), 2)
        m["latency_p95_s"] = round(lat[min(len(lat) - 1, int(0.95 * len(lat)))], 2)
    by = defaultdict(list)
    for r in conclusive:
        by[r["group"]].append(r["passed"])
    m["by_category"] = {k: {"passed": sum(v), "total": len(v)} for k, v in sorted(by.items())}
    return m


# ---------------------------------------------------------------- running against the real services
def install_llm_counter(svc, no_llm: bool) -> dict:
    """Count calls to the chat model. With no_llm the model is replaced by a stub, so Gemma is never loaded."""
    real, state = svc.ollama.chat, {"n": 0}

    def chat(messages):
        state["n"] += 1
        return "NO_LLM_RUN" if no_llm else real(messages)

    svc.ollama.chat = chat
    return state


def run_item(svc, item: dict, state: dict) -> dict:
    history: list[dict] = []
    for turn in item.get("turns", []):  # earlier turns of a multi-turn question
        r = svc.rag.answer(turn, history)
        history += [{"role": "user", "content": turn}, {"role": "assistant", "content": r.answer}]
    q = item["question"]
    hit = None
    if item["expect"].get("source") or item["expect"].get("sources_include_files"):
        raw = svc.store.query(svc.embeddings.embed_query(svc.rag._retrieval_query(q, history)), svc.settings.retrieval_top_k)
        hit = retrieval_hit(item, [{"filename": h.filename, "text": h.text} for h in raw])
    state["n"] = 0
    t0 = time.perf_counter()
    r = svc.rag.answer(q, history)
    return {"category": r.category, "answer": r.answer, "sources": r.sources, "hit": hit,
            "latency": time.perf_counter() - t0, "reached_llm": state["n"] > 0}


def preflight(svc, items, no_llm):
    s = svc.settings
    if svc.ollama.ping() is None:
        return [f"Ollama is not reachable at {s.ollama_base_url}. Start it first."]
    probs = []
    installed = svc.ollama.list_models()
    for name in ([s.ollama_embed_model] + ([] if no_llm else [s.ollama_chat_model])):
        if not svc.ollama.has_model(name, installed):
            probs.append(f"Model '{name}' is not installed: ollama pull {name}")
    have = {d["filename"] for d in svc.db.list_documents() if d["status"] == "indexed"}
    need = {it["expect"]["source"]["file"] for it in items if it["expect"].get("source")}
    need |= {f for it in items for f in it["expect"].get("sources_include_files", [])}
    if svc.store.count() == 0 or (need - have):
        probs.append(f"Policies missing from the index: {sorted(need - have) or 'all'}. "
                     "Run:  python -m scripts.ingest_samples")
    return probs


def pct(x):
    return "n/a" if x is None else f"{x * 100:.0f}%"


def render(m: dict, results: list[dict], no_llm: bool, runs: int, flaky: list[str]) -> str:
    lines = []
    lines.append(f"Questions: {m['questions']}   inconclusive: {m['inconclusive']}   runs: {runs}")
    lines.append("")
    rows = [("Overall pass rate", pct(m["overall_pass_rate"])), ("Retrieval hit rate (expected passage in top-k)", pct(m["retrieval_hit_rate"]))]
    if no_llm:
        rows += [("Answerable questions that pass the gate", pct(m["answerable_not_blocked_rate"])),
                 ("Off-topic questions stopped by the gate", pct(m["offtopic_blocked_by_gate_rate"]))]
    else:
        rows += [("Answer accuracy", pct(m["answer_accuracy"])), ("False refusal rate (lower is better)", pct(m["false_refusal_rate"])),
                 ("Unsupported-answer rate (hallucination proxy, lower is better)", pct(m["unsupported_answer_rate"])),
                 ("Refusal accuracy", pct(m["refusal_accuracy"])), ("Refusal type accuracy", pct(m["refusal_type_accuracy"])),
                 ("Citation correctness", pct(m["citation_correctness"])),
                 ("Answers with ungrounded numbers (review manually)", pct(m["answers_with_ungrounded_numbers"]))]
    if "latency_median_s" in m:
        rows.append(("Latency median / p95 (s)", f"{m['latency_median_s']} / {m['latency_p95_s']}"))
    if runs > 1:
        rows.append(("Flaky questions (result changed between runs)", str(len(flaky))))
    w = max(len(a) for a, _ in rows)
    lines += [f"{a.ljust(w)}  {b}" for a, b in rows]
    lines += ["", "By category:"]
    lines += [f"  {k.ljust(16)} {v['passed']}/{v['total']}" for k, v in m["by_category"].items()]
    bad = [r for r in results if r["passed"] is False]
    if bad:
        lines += ["", f"Failures ({len(bad)}):"]
        for r in bad:
            lines.append(f"  {r['id']} [{r['group']}] {r['question']}")
            lines += [f"      - {x}" for x in r["reasons"]]
            if r["answer"]:
                lines.append(f"      answer: {r['answer'][:220].strip()!r}")
    ung = [r for r in results if r.get("ungrounded_numbers")]
    if ung:
        lines += ["", "Answers with numbers not found in their sources (check these by hand):"]
        lines += [f"  {r['id']} {r['question']} -> {r['ungrounded_numbers']}" for r in ung]
    if flaky:
        lines += ["", f"Flaky across runs: {', '.join(flaky)}"]
    return "\n".join(lines)


def main(argv=None, settings=None, svc=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Evaluate the policy assistant.")
    ap.add_argument("--set", default=str(DEFAULT_SET))
    ap.add_argument("--no-llm", action="store_true")
    ap.add_argument("--validate-only", action="store_true")
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--category", help="comma-separated categories to run")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--fail-under", type=float)
    ap.add_argument("--max-false-refusal", type=float)
    ap.add_argument("--max-unsupported", type=float)
    ap.add_argument("--out", default=str(REPORT_DIR))
    args = ap.parse_args(argv)

    settings = settings or (svc.settings if svc else get_settings())
    items = load_set(Path(args.set))
    problems = validate_set(items, settings)
    if problems:
        print("The evaluation set has problems:\n  - " + "\n  - ".join(problems))
        return 2
    print(f"Evaluation set OK: {len(items)} questions, every expected passage exists in the sample files.")
    if args.validate_only:
        return 0
    if args.category:
        wanted = set(args.category.split(","))
        items = [i for i in items if i["category"] in wanted]
    if args.limit:
        items = items[: args.limit]
    if not items:
        print("No questions selected.")
        return 2

    if svc is None:
        from app.container import build_services
        svc = build_services(settings)
    setup = preflight(svc, items, args.no_llm)
    if setup:
        print("Cannot run:\n  - " + "\n  - ".join(setup))
        return 2

    state = install_llm_counter(svc, args.no_llm)
    all_results, per_item = [], defaultdict(list)
    started = time.time()
    for run in range(1, args.runs + 1):
        for n, it in enumerate(items, 1):
            out = run_item(svc, it, state)
            res = (score_item_no_llm if args.no_llm else score_item)(it, out)
            res["run"] = run
            all_results.append(res)
            per_item[it["id"]].append(res["passed"])
            mark = {True: "pass", False: "FAIL", None: "  ? "}[res["passed"]]
            print(f"[run {run}/{args.runs}] {n:>3}/{len(items)} {mark}  {it['id']} {it['question'][:60]}", flush=True)
    flaky = sorted(k for k, v in per_item.items() if len(set(v)) > 1)
    m = summarize(all_results, args.no_llm)
    text = render(m, all_results, args.no_llm, args.runs, flaky)
    print("\n" + "=" * 70 + "\n" + text)

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    meta = {"timestamp": stamp, "chat_model": settings.ollama_chat_model, "embed_model": settings.ollama_embed_model,
            "similarity_threshold": settings.similarity_threshold, "out_of_domain_threshold": settings.out_of_domain_threshold,
            "relative_margin": settings.relative_margin, "chunk_size": settings.chunk_size, "chunk_overlap": settings.chunk_overlap,
            "top_k": settings.retrieval_top_k, "mode": "no-llm" if args.no_llm else "full", "runs": args.runs,
            "duration_s": round(time.time() - started)}
    (out_dir / f"eval-{stamp}.json").write_text(json.dumps({"meta": meta, "metrics": m, "results": all_results}, indent=1, ensure_ascii=False), encoding="utf-8")
    (out_dir / f"eval-{stamp}.md").write_text(
        f"# Evaluation {stamp}\n\n```\n{json.dumps(meta, indent=1)}\n```\n\n```\n{text}\n```\n", encoding="utf-8")
    print(f"\nReport saved to {out_dir / ('eval-' + stamp + '.json')} (and .md)")

    code = 0
    if args.fail_under is not None and (m["overall_pass_rate"] or 0) < args.fail_under:
        print(f"FAIL: overall pass rate {pct(m['overall_pass_rate'])} is below {pct(args.fail_under)}"); code = 1
    if args.max_false_refusal is not None and (m.get("false_refusal_rate") or 0) > args.max_false_refusal:
        print(f"FAIL: false refusal rate {pct(m['false_refusal_rate'])} is above {pct(args.max_false_refusal)}"); code = 1
    if args.max_unsupported is not None and (m.get("unsupported_answer_rate") or 0) > args.max_unsupported:
        print(f"FAIL: unsupported-answer rate {pct(m['unsupported_answer_rate'])} is above {pct(args.max_unsupported)}"); code = 1
    return code


if __name__ == "__main__":
    sys.exit(main())
