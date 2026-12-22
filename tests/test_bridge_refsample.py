"""No-API tests for scripts/bridge_refsample.py (draw, blinding, scoring)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import bridge_refsample as br  # noqa: E402


def rec(pmid, tier, valid=True):
    return {"pmid": str(pmid), "valid_json": valid, "verdict": {"tier": tier} if valid else None}


def pool():
    tiers = ["exclude"] * 100 + ["context"] * 30 + ["supporting"] * 5 + ["core"] * 3 + ["unclear"] * 4
    r = [rec(i, t) for i, t in enumerate(tiers)]
    r.append(rec(999, None, valid=False))
    return {("new", "1"): r}


def test_stratum_invalid_goes_with_unclear():
    assert br.stratum(rec(1, None, valid=False)) == "core_unclear"
    assert br.stratum(rec(1, "core")) == "core_unclear"


def test_draw_sizes_seed_and_banned():
    banned = {"0", "1", "2"}
    s1 = br.draw_sample(pool(), banned, seed=7)
    s2 = br.draw_sample(pool(), banned, seed=7)
    assert s1 == s2
    assert not banned & {s["pmid"] for s in s1}
    cnt = {}
    for s in s1:
        cnt[s["stratum"]] = cnt.get(s["stratum"], 0) + 1
    assert cnt == {"exclude": 40, "context": 20, "supporting": 5, "core_unclear": 8}
    assert {s["flash_tier"] for s in s1 if s["stratum"] == "core_unclear"} == {"core", "unclear", "invalid"}
    assert br.draw_sample(pool(), banned, seed=8) != s1


def test_blind_has_no_flash_info_and_is_shuffled():
    sample = br.assign_sids(br.draw_sample(pool(), set(), seed=7))
    records = {("new", "1", s["pmid"]): {"title": "t" + s["pmid"], "abstract": "a"} for s in sample}
    rows = br.blind_rows(sample, records)
    assert len(rows) == len(sample)
    assert all(set(r) == {"sid", "branch", "pmid", "title", "abstract", "journal", "year"} for r in rows)
    assert [r["sid"] for r in rows] == sorted(r["sid"] for r in rows)
    assert [r["pmid"] for r in rows] != sorted(r["pmid"] for r in rows)  # shuffled across strata
    assert br.assign_sids(br.draw_sample(pool(), set(), seed=7)) == sample  # reproducible


def test_kappa_and_compare():
    c = br.compare([("core", "core"), ("supporting", "exclude"), ("exclude", "exclude"), ("context", "supporting")])
    assert (c["tp"], c["fn"], c["fp"], c["tn"]) == (1, 1, 1, 1)
    assert c["sens"] == 0.5 and abs(c["kappa"]) < 1e-9
    assert br.compare([("core", "core"), ("exclude", "exclude")])["kappa"] == 1.0
    assert br.compare([])["sens"] is None and br.kappa(0, 0, 0, 0) is None


def test_report_trigger_and_missed_list():
    rows = [{"source": "new", "branch": "1", "pmid": "1", "flash_tier": "exclude", "ref_tier": "core", "ref_reason": "x", "pro_tier": None},
            {"source": "new", "branch": "1", "pmid": "2", "flash_tier": "context", "ref_tier": "exclude", "ref_reason": "", "pro_tier": None},
            {"source": "new", "branch": "1", "pmid": "3", "flash_tier": "core", "ref_tier": "core", "ref_reason": "", "pro_tier": "core"}]
    assert [r["pmid"] for r in br.miss_table(rows)] == ["1"]
    md = br.build_report(rows, n_failed=0, n_sample=3)
    assert "| new/B1 | exclude | 1 | 1 | 0 | YES |" in md
    assert "| new/B1 | context | 1 | 0 | 0 | no | 3.000 |" in md


def test_parse_ref():
    ok = '{"tier": "core", "reason": "r"}\n[usage] {"model": "ref-model-v1", "output": 100}'
    j, u, served = br.parse_ref(ok)
    assert j["tier"] == "core" and served
    assert br.parse_ref('[usage] {"model": "ref-model-v1"}')[0] is None
    assert br.parse_ref('{"tier": "core"}\n[usage] {"model": "other-model-v1"}')[2] is False
    assert br.parse_ref("")[0] is None
