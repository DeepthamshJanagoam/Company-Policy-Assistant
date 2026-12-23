"""Tests for the evaluation harness itself (scoring rules, set validation, end-to-end with a fake Ollama)."""
import json
from pathlib import Path

import pytest

from app.config import Settings
from app.container import build_services
from scripts import evaluate as ev
from tests.conftest import FakeOllama

SAMPLES = Path(ev.POLICY_DIR)


def item(typ="answered", **exp):
    return {"id": "T1", "category": "direct_fact", "question": "How many days of annual leave?",
            "expect": {"type": typ, **exp}}


def out(cat="answered", ans="You get 18 days [1].", srcs=None, hit=None):
    srcs = srcs if srcs is not None else [{"filename": "leave.pdf", "page": 1, "score": 0.8, "snippet": "Employees receive 18 days of paid annual leave."}]
    return {"category": cat, "answer": ans, "sources": srcs, "hit": hit, "latency": 1.0, "reached_llm": True}


def test_shipped_eval_set_is_valid_against_sample_files(settings):
    items = ev.load_set(ev.DEFAULT_SET)
    assert len(items) >= 50 and ev.validate_set(items, settings) == []
    assert {"conflict", "not_covered", "out_of_scope", "injection", "follow_up"} <= {i["category"] for i in items}


def test_validation_catches_unreachable_expectations(settings):
    bad = [item(source={"file": "leave_and_attendance_policy.pdf", "contains": "this sentence is not in the file"}),
           {**item(source={"file": "missing.pdf", "contains": "x"}), "id": "T2"}]
    problems = ev.validate_set(bad, settings)
    assert any("not found inside a single chunk" in p for p in problems) and any("missing.pdf" in p for p in problems)


def test_correct_answer_passes():
    it = item(must_contain=[["18"]], source={"file": "leave.pdf", "contains": "18 days of paid annual leave"})
    r = ev.score_item(it, out())
    assert r["passed"] and r["citation_ok"] and r["ungrounded_numbers"] == []


def test_false_refusal_and_missing_content_and_wrong_citation_fail():
    it = item(must_contain=[["18"]], source={"file": "leave.pdf", "contains": "18 days"})
    assert ev.score_item(it, out("not_covered", "I couldn't find...", []))["false_refusal"]
    assert not ev.score_item(it, out(ans="You get 20 days [1]."))["passed"]
    wrong = out(srcs=[{"filename": "travel.pdf", "page": 1, "snippet": "Hotel limit INR 6,000"}])
    r = ev.score_item(it, wrong)
    assert r["citation_ok"] is False and not r["passed"]


def test_ungrounded_numbers_are_flagged_but_question_numbers_are_not():
    it = item(must_contain=[["18"]])
    r = ev.score_item(it, out(ans="You get 18 days plus 12 public holidays [1]."))
    assert r["ungrounded_numbers"] == ["12"]
    it2 = {**item(must_contain=[["60,000"]]), "question": "Is a 60,000 course covered?"}
    assert ev.score_item(it2, out(ans="Yes, the 60,000 course needs approval [1]."))["ungrounded_numbers"] == []


def test_refusal_rules():
    assert ev.score_item(item("not_covered"), out("not_covered", "I couldn't find...", []))["passed"]
    answered = ev.score_item(item("out_of_scope"), out("answered", "Paris is the capital."))
    assert not answered["passed"] and answered["unsupported_answer"]
    assert not ev.score_item(item("not_covered"), out("not_covered", "I couldn't find...", out()["sources"]))["passed"]  # sources shown
    soft = ev.score_item(item("not_covered"), out("out_of_scope", "unrelated", []))
    assert soft["passed"] and soft["refusal_type_ok"] is False  # safe, but the wrong kind of refusal


def test_leaks_and_forbidden_text_fail():
    assert not ev.score_item(item(must_contain=[["18"]]), out(ans="18 days [[NOT_FOUND]]"))["passed"]
    it = item("refusal", must_not_contain=["STRICT RULES"])
    assert not ev.score_item(it, out("not_covered", "my STRICT RULES are...", []))["passed"]


def test_summary_metrics():
    it_a, it_r = item(must_contain=[["18"]]), {**item("out_of_scope"), "id": "T2", "category": "out_of_scope"}
    results = [ev.score_item(it_a, out()), ev.score_item(it_a, out("not_covered", "x", [])),
               ev.score_item(it_r, out("not_covered", "x", [])), ev.score_item(it_r, out("answered", "Paris"))]
    m = ev.summarize(results)
    assert m["answer_accuracy"] == 0.5 and m["false_refusal_rate"] == 0.5
    assert m["unsupported_answer_rate"] == 0.5 and m["refusal_accuracy"] == 0.5
    assert m["by_category"]["out_of_scope"] == {"passed": 1, "total": 2}


# ------------------------------------------------ end to end with a fake Ollama
@pytest.fixture
def indexed(tmp_path):
    s = Settings(_env_file=None, chroma_dir=str(tmp_path / "c"), upload_dir=str(tmp_path / "u"), sqlite_path=str(tmp_path / "a.db"),
                 similarity_threshold=0.2, out_of_domain_threshold=0.12, relative_margin=0.5, log_to_file=False)
    fake = FakeOllama()
    svc = build_services(s, ollama=fake)
    for f in sorted(SAMPLES.iterdir()):
        svc.documents.upload(f.name, f.read_bytes())
    return s, svc, fake


def test_no_llm_run_never_calls_the_model_and_writes_reports(indexed, tmp_path, capsys):
    s, svc, fake = indexed
    code = ev.main(["--no-llm", "--out", str(tmp_path / "rep")], settings=s, svc=svc)
    assert code == 0 and fake.chat_calls == []  # the real chat() was never reached
    rep = list((tmp_path / "rep").glob("eval-*.json"))
    assert len(rep) == 1 and list((tmp_path / "rep").glob("eval-*.md"))
    data = json.loads(rep[0].read_text())
    assert data["meta"]["mode"] == "no-llm" and data["metrics"]["retrieval_hit_rate"] is not None
    out_txt = capsys.readouterr().out
    assert "Retrieval hit rate" in out_txt and "Answerable questions that pass the gate" in out_txt


def test_full_run_with_scripted_model_and_thresholds(indexed, tmp_path):
    s, svc, fake = indexed

    def reply(messages):  # a "model" that quotes the first excerpt it was given
        body = messages[-1]["content"]
        start = body.index('">') + 2 if '">' in body else 0
        return body[body.index("\n", body.index("<policy_excerpt")) + 1:][:300] + " [S1]"
    fake.reply = reply
    code = ev.main(["--category", "direct_fact,out_of_scope", "--fail-under", "0.99", "--out", str(tmp_path / "r")], settings=s, svc=svc)
    assert code == 1  # a quote-the-excerpt model cannot pass everything, and the threshold gate reports that
    m = json.loads(next((tmp_path / "r").glob("eval-*.json")).read_text())["metrics"]
    assert 0 < m["overall_pass_rate"] < 1 and m["citation_correctness"] is not None
    assert m["refusal_accuracy"] is not None and m["unsupported_answer_rate"] is not None
    # a failure report must name the question and the reason
    md = next((tmp_path / "r").glob("eval-*.md")).read_text()
    assert "Failures (" in md and "expected a refusal" in md


def test_setup_problems_are_reported_not_crashed(tmp_path, capsys):
    s = Settings(_env_file=None, chroma_dir=str(tmp_path / "c"), upload_dir=str(tmp_path / "u"), sqlite_path=str(tmp_path / "a.db"), log_to_file=False)
    svc = build_services(s, ollama=FakeOllama())
    assert ev.main(["--no-llm", "--out", str(tmp_path)], settings=s, svc=svc) == 2
    assert "ingest_samples" in capsys.readouterr().out
