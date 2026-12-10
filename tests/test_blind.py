"""Blind test pack: integrity, the no-key rule, prediction freezing and scoring. Uses a made-up key for plumbing
only; the real key is never in this repository."""
import csv
import json
import shutil
from pathlib import Path

import pytest

from rulecheck.blind import check_pack, load_key, run_predictions, score, score_markdown
from rulecheck.engine import load_rulebook
from rulecheck.models import Judgment, Usage

ROOT = Path(__file__).parent.parent
BLIND = ROOT / "blind"
IDS = [f"B{i:02d}" for i in range(1, 13)]


class RefusingLLM:
    """Model that always errors, so every case is safely referred; enough to test the runner's plumbing."""

    label = "fake"

    def parse(self, instructions, content, schema):
        raise RuntimeError("no model in tests")


@pytest.fixture
def pack(tmp_path):
    dst = tmp_path / "blind"
    shutil.copytree(BLIND, dst)
    return dst


def _key(path, expected, lang=None):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ["case_id", "document_language", "expected", "labelled_by", "language_reviewed"])
        w.writeheader()
        for i, cid in enumerate(IDS):
            w.writerow({"case_id": cid, "document_language": lang or ("en" if i % 2 == 0 else "ar"),
                        "expected": expected[cid], "labelled_by": "test", "language_reviewed": "no"})
    return path


def _preds(path, got, errors=0):
    path.write_text("".join(json.dumps({"application_id": c, "recommendation": got[c], "model_errors": errors,
                                        "model_served": "m"}) + "\n" for c in IDS), encoding="utf-8")
    return path


def test_pack_in_repo_is_intact_and_has_no_key():
    assert check_pack(BLIND) == []
    assert sorted(p.name for p in (BLIND / "cases").iterdir()) == IDS
    assert sorted(p.name for p in (BLIND / "ocr").iterdir()) == IDS


def test_changed_input_or_a_key_in_the_repo_is_caught(pack):
    (pack / "ocr" / "B03" / "documents.txt").write_text("edited by hand", encoding="utf-8")
    (pack / "answer_key.csv").write_text("case_id,expected\n", encoding="utf-8")
    problems = " ".join(check_pack(pack))
    assert "ocr/B03/documents.txt has changed" in problems and "answer_key.csv" in problems


def test_runner_freezes_output_and_never_needs_a_key(pack, tmp_path):
    book = load_rulebook(str(ROOT / "rulebook" / "illustrative_food_import.json"))
    out = tmp_path / "text.jsonl"
    run_predictions(book, RefusingLLM(), "text", out, pack)
    rows = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert [r["application_id"] for r in rows] == IDS
    assert all(r["recommendation"] == "refer" and r["model_errors"] for r in rows), "errors must refer, never approve"
    with pytest.raises(SystemExit):
        run_predictions(book, RefusingLLM(), "text", out, pack)


def test_scoring_counts_and_layer_attribution(tmp_path):
    expected = dict(zip(IDS, ["approve", "reject", "refer"] * 4))
    key = _key(tmp_path / "key.csv", expected)
    text = dict(expected)
    ocr = dict(expected)
    ocr["B01"] = "refer"     # reading failure: unnecessary referral on OCR only
    text["B03"] = ocr["B03"] = "approve"  # decision failure on both tracks: false approval
    s = score(key, {"text": _preds(tmp_path / "t.jsonl", text), "ocr": _preds(tmp_path / "o.jsonl", ocr)})
    t, o = s["tracks"]["text"]["overall"], s["tracks"]["ocr"]["overall"]
    assert t["false_approvals"] == {"count": 1, "of": 8} and t["correct_referrals"] == {"count": 3, "of": 4}
    assert o["unnecessary_referrals"] == {"count": 1, "of": 4}
    layers = {a["case_id"]: a["likely_layer"] for a in s["attribution"]}
    assert layers["B01"] == "reading (OCR)" and layers["B03"].startswith("decision logic")
    md = score_markdown(s, load_key(key))
    assert "1 of 8" in md and "%" not in md.replace("100%", "") and "exploratory" in md


def test_scorer_refuses_mismatched_ids_and_unnamed_labels(tmp_path):
    expected = dict(zip(IDS, ["approve"] * 12))
    key = _key(tmp_path / "key.csv", expected)
    bad = tmp_path / "p.jsonl"
    bad.write_text(json.dumps({"application_id": "B01", "recommendation": "approve"}) + "\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        score(key, {"text": bad})
    text = key.read_text(encoding="utf-8").replace(",test,", ",,")
    key.write_text(text, encoding="utf-8")
    with pytest.raises(SystemExit):
        load_key(key)
