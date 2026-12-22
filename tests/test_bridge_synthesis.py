"""Tests for scripts/bridge_synthesis.py on fabricated rows (no real extraction data)."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import bridge_synthesis as bs


def F(**kw):
    d = dict(linear_models="ridge", nonlinear_models="random forest", metric_and_unit="Pearson correlation",
             uncertainty_reported="standard deviation", result_per_class_as_reported="")
    d.update(kw)
    return d


def test_direction_disjoint_nonlinear():
    c, sub, mt = bs.code_direction(F(result_per_class_as_reported="ridge 0.50 ± 0.02; random forest 0.70 ± 0.02"), None)
    assert (c, mt) == ("1", "correlation")


def test_direction_disjoint_linear():
    assert bs.code_direction(F(result_per_class_as_reported="ridge 0.80 ± 0.02; random forest 0.60 ± 0.02"), None)[0] == "2"


def test_direction_overlap_is_3():
    assert bs.code_direction(F(result_per_class_as_reported="ridge 0.60 ± 0.05; random forest 0.65 ± 0.05"), None)[0] == "3"


def test_direction_lower_better_metric():
    f = F(metric_and_unit="RMSE", result_per_class_as_reported="ridge 2.0 ± 0.1; random forest 1.0 ± 0.1")
    assert bs.code_direction(f, None)[0] == "1"


def test_direction_no_uncertainty_is_4_with_sublabel():
    c, sub, _ = bs.code_direction(F(uncertainty_reported="none", result_per_class_as_reported="ridge 0.5; random forest 0.7"), None)
    assert (c, sub) == ("4", "nl>lin")


def test_pvalue_only_is_4():
    c, _, _ = bs.code_direction(F(uncertainty_reported="p-values (t-test)", result_per_class_as_reported="ridge 0.5; random forest 0.7"), None)
    assert c == "4"


def test_unparsable_with_uncertainty_is_NA_not_guessed():
    assert bs.code_direction(F(result_per_class_as_reported="nonlinear better"), None)[0] == "NA"


def test_override_resolves_and_touching_intervals_overlap():
    ov = dict(higher_better="y", lin_value="0.5", lin_lo="0.4", lin_hi="0.6", nl_value="0.7", nl_lo="0.6", nl_hi="0.8", interval_reported="y")
    assert bs.code_direction(F(), ov)[0] == "3"
    ov.update(nl_lo="0.61")
    assert bs.code_direction(F(), ov)[0] == "1"


def test_rob_b1_rule():
    low = {k: "low" for k in bs.B1_FIRST6}
    assert bs.rob_b1(low) == "low"
    assert bs.rob_b1({**low, "same_split": "high"}) == "high"
    assert bs.rob_b1({**low, "target_not_in_input": "high"}) == "high"
    assert bs.rob_b1({**low, "equal_tuning": "high"}) == "unclear"  # item 4 high is not in the High rule
    assert bs.rob_b1({**low, "external_test": "absent"}) == "low"   # item 9 excluded


def test_rob_b2_rule():
    R = {k: "low" for k in ("random_or_baseline_control", "all_rounds_reported", "initial_design_stated", "real_vs_simulated")}
    assert bs.rob_b2({"real_or_simulated": "real", "random_or_baseline_control": "y"}, R) == "low"
    assert bs.rob_b2({"real_or_simulated": "simulated"}, R) == "high"
    assert bs.rob_b2({"real_or_simulated": "real", "random_or_baseline_control": "n"}, R) == "high"
    assert bs.rob_b2({"real_or_simulated": "real", "random_or_baseline_control": "y"}, {**R, "all_rounds_reported": "unclear"}) == "unclear"


def test_normalisers():
    assert bs.yn("yes") == "y" and bs.yn("n (regression)") == "n" and bs.yn("not stated") == "not stated"
    assert bs.is_classification("binary classification (A vs B)") and not bs.is_classification("regression (continuous)")
    assert bs.first_num("20,000 cells") == 20000 and bs.first_num("1.5k") == 1500
    assert bs.bin_np(0.5) == "<1" and bs.bin_np(10) == ">=10"
    assert bs.is_preprint({"journal": "bioRxiv : the preprint server"}) and not bs.is_preprint({"journal": "Genome Res", "doi": "10.1101/gr.123"})
    assert bs.is_preprint({"doi": "10.1101/2024.01.02.123"})


def _row(pm, d, rob="low", tier="core", fam="a3", ext="n", pre="n", **kw):
    r = dict(pmid=pm, direction=d, overall_rob=rob, tier=tier, family=fam, external_test=ext, preprint=pre, other_moderator="not stated",
             n_bin="<100", p_bin="not stated", np_bin="not stated", split_unit="random", fs_inside_folds="y", equal_tuning_rob="low",
             linear_baseline_tuned="y", target_in_input="n", same_split_rob="low", panel="quantitative")
    r.update(kw)
    return r


def test_candidates_ranking_and_fit_none():
    rows = [_row("1", "1"), _row("2", "1", fam="b", ext="y"), _row("3", "2"), _row("4", "3"), _row("5", "4"),
            _row("6", "1", rob="high", tier="supporting")]
    _, cands, _ = bs.moderator_tables(rows)
    top = cands[0]
    assert top["rank"] == 1 and top["direction"] == "1" and top["c1_lowrob_core_consistent"] == 2
    assert top["c2_contradicting"] == 1 and top["c3_families_in_consistent"] == 2 and top["c4_consistent_with_external"] == 1
    n, none_all, none_active, reasons = bs.fit_none(rows, cands)
    assert n == 6 and none_all == 2  # codes 3 and 4 fit nothing
    assert reasons["direction_within_uncertainty"] == 1


def test_certainty_levels():
    base = [_row("1", "1"), _row("2", "1")]
    assert bs.certainty(base) == "moderate"
    assert bs.certainty([_row("1", "1"), _row("2", "1", ext="y")]) == "high"
    assert bs.certainty([_row("1", "1")]) == "low"
    assert bs.certainty([_row("1", "1"), _row("2", "2")]).startswith("very_low")
    assert bs.certainty([_row("1", "1", rob="high")]) == "very_low"
    assert bs.certainty([_row("1", "1", pre="y"), _row("2", "1", pre="y")]).startswith("very_low")


def _write(d, branch, sid, status, valid, fields=None, rob=None):
    os.makedirs(f"{d}/b{branch}", exist_ok=True)
    rec = dict(sid=sid, branch=branch, pmid=sid, status=status, valid=valid)
    if valid:
        rec["extraction"] = dict(fields={k: {"value": v, "quote": ""} for k, v in (fields or {}).items()},
                                 rob={k: {"rating": v, "quote": ""} for k, v in (rob or {}).items()})
    json.dump(rec, open(f"{d}/b{branch}/{sid}.json", "w"))


def test_end_to_end_counts(tmp_path):
    ex, p2, out = str(tmp_path / "ex"), str(tmp_path / "p2"), str(tmp_path / "out")
    os.makedirs(f"{p2}/new")
    for b in "12":
        open(f"{p2}/new/records_b{b}.jsonl", "w").write("".join(json.dumps(dict(pmid=p, journal="bioRxiv" if p == "11" else "J", doi="", year="2020")) + "\n" for p in "11 12 13 14 21 22".split()))
        open(f"{p2}/new/screen_pro_b{b}.jsonl", "w").write("".join(json.dumps(dict(pmid=p, verdict=dict(family="a3"))) + "\n" for p in "11 12 13 14 21 22".split()))
    open(f"{ex}/pmids_b1.jsonl", "w") if os.path.isdir(ex) else os.makedirs(ex)
    tiers = {"11": "core", "12": "supporting", "13": "core", "14": "unclear"}
    open(f"{ex}/pmids_b1.jsonl", "w").write("".join(json.dumps(dict(pmid=k, pro_tier=v)) + "\n" for k, v in tiers.items()) + json.dumps(dict(pmid="15", pro_tier="core")) + "\n")
    open(f"{ex}/pmids_b2.jsonl", "w").write(json.dumps(dict(pmid="21", pro_tier="core")) + "\n" + json.dumps(dict(pmid="22", pro_tier="supporting")) + "\n")
    f1 = dict(family="a3", metric_and_unit="Pearson correlation", uncertainty_reported="none", linear_models="ridge", nonlinear_models="forest",
              result_per_class_as_reported="ridge 0.5; forest 0.7", external_or_shifted_test="y", classification_outcome_flag="n",
              self_benchmark="y", linear_baseline_tuned="n")
    good = {k: "low" for k in bs.B1_FIRST6}
    _write(ex, "1", "11", "READ", True, f1, good)
    _write(ex, "1", "12", "READ", True, {**f1, "classification_outcome_flag": "y"}, {**good, "same_split": "high"})
    _write(ex, "1", "13", "NO_FULLTEXT", None)
    _write(ex, "1", "14", "READ", True, f1, good)
    _write(ex, "2", "21", "READ", True, dict(loop_design="Bayesian optimisation", n_rounds="3", real_or_simulated="real", random_or_baseline_control="y",
                                            model_type_comparison="y", all_rounds_reported="y", readout_type="titre"),
           dict(random_or_baseline_control="low", all_rounds_reported="low", initial_design_stated="low", real_vs_simulated="low"))
    _write(ex, "2", "22", "INVALID", False)
    res = bs.run(type("A", (), dict(extract_dir=ex, pass2_dir=p2, ref_result="none", outdir=out, direction_overrides=None,
                                    include_unclear_tier=False, seed=1))())
    assert [r["pmid"] for r in res["b1"]] == ["11", "12"]          # unclear tier and NO_FULLTEXT excluded
    assert res["b1"][0]["overall_rob"] == "low" and res["b1"][0]["preprint"] == "y" and res["b1"][0]["direction"] == "4"
    assert res["b1"][1]["panel"] == "classification" and res["b1"][1]["overall_rob"] == "high"
    assert len(res["b2"]) == 1 and res["b2"][0]["overall_rob"] == "low" and res["b2"][0]["loop_category"] == "bayesian_optimisation"
    txt = open(f"{out}/SUMMARY.md").read()
    assert "PENDING_not_yet_written" in txt and "FLAGS" in txt
    for f in ("rows_b1.tsv", "b1_candidates_ranked.tsv", "b2_design_categories.tsv", "status_counts.tsv"):
        assert os.path.exists(f"{out}/{f}")
    st = {(r["branch"], r["status"], r["tier"]): r["n"] for r in __import__("csv").DictReader(open(f"{out}/status_counts.tsv"), delimiter="\t")}
    assert st[("1", "PENDING_not_yet_written", "all")] == "1"   # pmid 15 listed, no json
