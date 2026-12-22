import csv, sys
import pytest
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_recount_v2 as b

V2 = b.V2

def test_kappa_perfect_and_chance():
    assert b.cohen_kappa(list("aabb"), list("aabb")) == 1.0
    assert abs(b.cohen_kappa(list("aabb"), list("abab"))) < 1e-9

def test_quote_check_substring(tmp_path, monkeypatch):
    monkeypatch.setattr(b, "ROOT", tmp_path)
    (tmp_path / "s.txt").write_text("alpha  beta\ngamma")
    ok = {"q": "alpha beta || gamma", "s": "s.txt"}
    assert b.quote_check(ok, "q", "s") == "OK"
    assert b.quote_check({"q": "delta", "s": "s.txt"}, "q", "s") == "FAIL"
    assert b.quote_check({"q": "", "s": "s.txt"}, "q", "s") == ""

@pytest.mark.skipif(not V2.exists(), reason="Requires full internal handoff/recount/recount_v2.tsv archive")
def test_v2_rows_and_labels():
    rows = list(csv.DictReader(V2.open(), delimiter="\t"))
    assert len(rows) == 15
    assert Counter(r["new_verdict"] for r in rows) == Counter({"win non-linear": 5, "no_linear_comparator": 5,
        "pending_verification": 2, "mixed": 1, "context_only": 1, "ineligible_review": 1})
    assert Counter(r["old_stratum"][:5] for r in rows) == Counter({"multi": 6, "singl": 9})
    assert all(r["evidence_quote_check"] != "FAIL" and r["linear_quote_check"] != "FAIL" for r in rows)
    g = next(r for r in rows if r["citekey"] == "gayoso2021totalvi")
    assert g["new_stratum"].startswith("context")
