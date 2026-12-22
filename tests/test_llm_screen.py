"""Tests for scripts/llm_screen.py (no API calls)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import llm_screen as ls  # noqa: E402

REC = {"row_id": "X", "source": "sample", "title": "T title", "abstract": "We predict protein from RNA and ATAC."}
GOOD = {"c1": "yes", "c2": "yes", "c3": "no", "c4": "yes", "arm": "linear", "target_in_input": "n",
        "decision": "include", "quote": "predict protein from RNA"}


def test_validate_ok():
    assert ls.validate(dict(GOOD), REC) == ""


def test_validate_quote_not_substring():
    assert ls.validate({**GOOD, "quote": "invented text"}, REC) == "quote not a substring"


def test_validate_bad_enum_and_missing():
    assert "bad value" in ls.validate({**GOOD, "arm": "maybe"}, REC)
    bad = dict(GOOD)
    del bad["c1"]
    assert "missing" in ls.validate(bad, REC)


def test_validate_whitespace_normalised():
    assert ls.validate({**GOOD, "quote": "predict  protein\nfrom RNA"}, REC) == ""


def test_parse_reply_with_fence():
    assert ls.parse_reply('```json\n{"a": 1}\n```') == {"a": 1}
    assert ls.parse_reply("no json") is None


def test_kappa():
    assert ls.kappa(["a", "b", "a", "b"], ["a", "b", "a", "b"]) == 1.0
    assert ls.kappa(["a", "a"], ["a", "a"]) is None
    assert ls.kappa(["a", "b", "a", "b"], ["b", "a", "b", "a"]) == pytest.approx(-1.0)
    assert ls.kappa(["a", "a", "b", "b"], ["a", "b", "a", "b"]) == pytest.approx(0.0)


def test_upper_bound():
    assert ls.upper_bound(0, 150) == pytest.approx(0.02)
    assert 0.02 < ls.upper_bound(2, 150) < 0.06


def test_dry_run_selection_is_seeded(tmp_path, monkeypatch):
    hd = tmp_path / "handscreen"
    hd.mkdir()
    cand_lines = ["row_id,title,abstract"] + [f"C{i},Title {i},Abstract {i}" for i in range(10)]
    samp_lines = ["row_id,title,abstract"] + [f"S{i},Sample {i},Abstract {i}" for i in range(10)]
    (hd / "candidates_sheet.csv").write_text("\n".join(cand_lines) + "\n")
    (hd / "agreement_sample_sheet.csv").write_text("\n".join(samp_lines) + "\n")
    monkeypatch.setattr(ls, "ROOT", tmp_path)
    a = ls.load_records(10, 1)
    b = ls.load_records(10, 1)
    assert [r["row_id"] for r in a] == [r["row_id"] for r in b]
    assert sum(r["source"] == "candidates" for r in a) == 5 and len(a) == 10
    assert set(a[0]) == {"row_id", "source", "title", "abstract"}  # only title+abstract fields kept


def test_summarise_fn_rate():
    recs = [{"row_id": f"S{i}", "source": "sample", "title": "t", "abstract": "a"} for i in range(4)]
    ok = lambda d: {"status": "ok", "parsed": {**GOOD, "decision": d}, "usage": None, "secs": 1.0}  # noqa: E731
    A = {"S0": ok("include"), "S1": ok("exclude"), "S2": ok("exclude"), "S3": ok("exclude")}
    B = {k: ok("exclude") for k in A}
    s = ls.summarise(recs, A, B)
    assert s["false_negative_X2"]["n_include"] == {"A": 1, "B": 0, "either": 1, "both": 0}
