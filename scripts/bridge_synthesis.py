"""Mechanical synthesis tables for the bridge search (BRIDGE_PROTOCOL sec 7, 7A, 9, 9.1-9.7, 9A). No LLM calls.

Usage:
  python3 -I scripts/bridge_synthesis.py [--extract-dir handoff/bridge/full_extract] [--pass2-dir handoff/bridge/full_pass2]
        [--ref-result handoff/bridge/full_ref/RESULT.md] [--outdir handoff/bridge/full_synth]
        [--direction-overrides FILE.tsv] [--include-unclear-tier] [--seed 20261201]
Inputs: <extract-dir>/b{1,2}/*.json (primary; only status READ and valid=true rows count), pmids_b{1,2}.jsonl (tier),
  <pass2-dir>/{new,prev}/{records,screen_pro}_b*.jsonl (source, journal, pro family). Insulation (sec 9A): reads nothing else.
Direction codes need numbers per class; the extraction stores them only as free text, so a conservative regex parser is used
and anything it cannot parse is code "NA" (unresolved), never guessed. --direction-overrides gives structured numbers:
  TSV columns sid, branch, higher_better(y/n), lin_value, lin_lo, lin_hi, nl_value, nl_lo, nl_hi, interval_reported(y/n).
Output: tables as TSV + SUMMARY.md (counts and flags only; no interpretation). Deterministic (sorted, seed only recorded)."""
import argparse, csv, glob, json, logging, os, re, sys
from collections import Counter, defaultdict

LOG = logging.getLogger("bridge_synthesis")
FAMILIES = ["a1", "a2", "a3", "b", "c", "d", "e"]
CODES = ["1", "2", "3", "4", "NA"]
CODE_NAME = {"1": "nonlinear_better", "2": "linear_better", "3": "within_uncertainty", "4": "uncertainty_not_reported", "NA": "unresolved"}
base = lambda s: str(s).split("(")[0]
PREPRINT_J = re.compile(r"biorxiv|medrxiv|arxiv|research square|preprints|ssrn", re.I)
PREPRINT_DOI = re.compile(r"^10\.1101/\d{4}\.\d\d\.\d\d")


# ---------- loading ----------
def read_jsonl(p):
    if not os.path.exists(p):
        return []
    return [json.loads(l) for l in open(p) if l.strip()]


def load_meta(extract_dir, pass2_dir, branch):
    """tier (pmids file), source/journal/doi/year (pass2 records), pro family (pass2 screen) keyed by pmid."""
    tier = {r["pmid"]: r.get("pro_tier", "") for r in read_jsonl(f"{extract_dir}/pmids_b{branch}.jsonl")}
    meta = {}
    for src in ("new", "prev"):
        rec = {r["pmid"]: r for r in read_jsonl(f"{pass2_dir}/{src}/records_b{branch}.jsonl")}
        fam = {r["pmid"]: ((r.get("verdict") or {}).get("family", "")) for r in read_jsonl(f"{pass2_dir}/{src}/screen_pro_b{branch}.jsonl")}
        for pm in set(rec) | set(fam):
            r = rec.get(pm, {})
            meta.setdefault(pm, dict(source=src, journal=r.get("journal", ""), year=r.get("year", ""), doi=r.get("doi", ""),
                                     pro_family=fam.get(pm, "")))
    return tier, meta


def load_rows(extract_dir, branch):
    """All per-paper json records of one branch, keys normalised (parenthesised suffix stripped)."""
    out = []
    for p in sorted(glob.glob(f"{extract_dir}/b{branch}/*.json")):
        try:
            d = json.load(open(p))
        except Exception as e:  # file being written
            LOG.warning("unreadable %s: %s", p, e)
            continue
        e = d.get("extraction") or {}
        val = lambda v: str(v.get("value", "")).strip() if isinstance(v, dict) else str(v).strip()
        d["F"] = {base(k): val(v) for k, v in (e.get("fields") or {}).items()}
        d["R"] = {base(k): str(v.get("rating", "unclear")).strip().lower() if isinstance(v, dict) else str(v).lower()
                  for k, v in (e.get("rob") or {}).items()}
        out.append(d)
    return out


# ---------- normalisation ----------
def yn(s):
    s = str(s).strip().lower()
    if re.match(r"^(y|yes|true)\b", s):
        return "y"
    if re.match(r"^(n|no|false)\b", s):
        return "n"
    return "not stated"


def is_classification(s):
    s = str(s).strip().lower()
    if re.search(r"regression|continuous", s) and not re.search(r"^(y|yes|true)\b", s):
        return False
    return bool(re.match(r"^(y|yes|true|classification|binary|multi)", s) or re.search(r"classif", s))


def split_class(s):
    s = str(s).lower()
    for k in ("cell", "donor", "batch", "cohort", "environment", "random"):
        if k in s:
            return k
    return "not stated" if "not stated" in s or not s else "other"


def first_num(s):
    m = re.search(r"(\d[\d,]*\.?\d*)\s*([kKmM])?\b", str(s))
    if not m:
        return None
    try:
        v = float(m.group(1).replace(",", ""))
    except ValueError:
        return None
    return v * {"k": 1e3, "m": 1e6}.get((m.group(2) or "").lower(), 1)


def bin_n(v):
    return "not stated" if v is None else "<100" if v < 100 else "100-999" if v < 1000 else ">=1000"


def bin_p(v):
    return "not stated" if v is None else "<1000" if v < 1000 else "1000-9999" if v < 10000 else ">=10000"


def bin_np(v):
    return "not stated" if v is None else "<1" if v < 1 else "1-<10" if v < 10 else ">=10"


def metric_type(s):
    s = str(s).lower()
    if re.search(r"rmse|\bmse\b|\bmae\b|error|rmsd|\bloss\b|mape", s):
        return "error"
    if re.search(r"\br\^?2\b|r-squared|coefficient of determination|variance explained", s):
        return "r2"
    if re.search(r"prediction accuracy|correlation|pearson|spearman|\br\b", s):
        return "correlation"
    if re.search(r"auc|auroc|accuracy|f1|\bmcc\b|precision|recall|sensitivity|specificity", s):
        return "classification_metric"
    return "other"


def is_preprint(meta):
    return bool(PREPRINT_J.search(meta.get("journal", "")) or PREPRINT_DOI.match(meta.get("doi", "")))


# ---------- risk of bias (7A) ----------
B1_FIRST6 = ["same_split", "group_level_split", "feature_selection_inside_folds", "equal_tuning", "tuned_linear_baseline", "target_not_in_input"]


def rob_b1(R):
    if any(R.get(k) == "high" for k in ("same_split", "feature_selection_inside_folds", "target_not_in_input")):
        return "high"
    return "low" if all(R.get(k) == "low" for k in B1_FIRST6) else "unclear"  # item 9 excluded [P2-8]


def sim_status(s):
    s = str(s).lower()
    sim, real = bool(re.search(r"simulat|silico|synthetic|retrospective", s)), bool(re.search(r"real|experiment|in vitro|wet|vivo", s))
    return "real_and_simulated" if sim and real else "simulated" if sim else "real" if real else "not stated"


def rob_b2(F, R):
    ctrl = yn(F.get("random_or_baseline_control", ""))
    if R.get("real_vs_simulated") == "high" or sim_status(F.get("real_or_simulated", "")) == "simulated" \
            or R.get("random_or_baseline_control") == "high" or ctrl == "n":
        return "high"
    items = ["random_or_baseline_control", "all_rounds_reported", "initial_design_stated", "real_vs_simulated"]
    return "low" if all(R.get(k) == "low" for k in items) else "unclear"


# ---------- direction coding (9.2) ----------
NUM = r"-?\d*\.?\d+"


def _class_tokens(s):
    return [t.strip().lower() for t in re.split(r"[,;/]|\band\b|\(|\)", s) if len(t.strip()) >= 2 and t.strip().lower() != "not stated"]


def _segment_values(seg, names):
    """value, lo, hi (None if absent) or 'range' marker for an unbracketed range."""
    for n in sorted(names, key=len, reverse=True):
        seg = seg.replace(n, " ")
    seg = re.sub(r"\bR\^?2\b|95\s*%|\bL\d\b", " ", seg, flags=re.I)
    m = re.search(rf"({NUM})\s*(?:±|\+/-|\+-)\s*({NUM})", seg)
    if m:
        v, s = float(m.group(1)), float(m.group(2))
        return v, v - s, v + s
    m = re.search(rf"({NUM})\s*[\(\[]\s*(?:CI[:,]?\s*)?({NUM})\s*(?:-|–|to|,)\s*({NUM})\s*[\)\]]", seg)
    if m:
        return float(m.group(1)), float(m.group(2)), float(m.group(3))
    if re.search(rf"{NUM}\s*(?:–|to)\s*{NUM}", seg):
        return "range"
    m = re.search(NUM, seg)
    return (float(m.group(0)), None, None) if m else None


def parse_result(text, lin_names, nl_names):
    """-> (lin, nl) each (v, lo, hi) or None if not mechanically resolvable."""
    ln, nn = _class_tokens(lin_names), _class_tokens(nl_names)
    found = {}
    for seg in re.split(r";|\bvs\.?\b|\bversus\b|\bwhile\b|\bwhereas\b|\bcompared (?:to|with)\b", text.lower()):
        has = lambda t: re.search(r"(?<!\w)" + re.escape(t) + r"(?!\w)", seg)
        isn, isl = any(has(t) for t in nn), any(has(t) for t in ln)
        if not isn and not isl:
            isn, isl = bool(re.search(r"non-?linear|neural|forest|boost|kernel|deep", seg)), bool(re.search(r"(?<!non-)(?<!non)\blinear|ridge|lasso|gblup|elastic", seg))
        if isn == isl:
            continue
        cls = "nl" if isn else "lin"
        if cls not in found:
            v = _segment_values(seg, ln + nn)
            if v and v != "range":
                found[cls] = v
    return (found.get("lin"), found.get("nl")) if len(found) == 2 else None


def interval_reported(u):
    u = str(u).strip().lower()
    if not u or u in ("none", "not stated", "n", "no"):
        return False
    if re.search(r"p[- ]?value", u) and not re.search(r"sd|standard|ci\b|confidence|\bse\b|iqr|range|min|repeat|interval", u):
        return False
    return True


def code_direction(F, ovr):
    """-> (code, sublabel, metric_type). Intervals must not overlap for 1/2 (9.2)."""
    mt = metric_type(F.get("metric_and_unit", ""))
    if ovr:
        hb = ovr.get("higher_better") or ("n" if mt == "error" else "y")
        pair = tuple((float(ovr[p + "_value"]) if ovr.get(p + "_value") else None,
                      float(ovr[p + "_lo"]) if ovr.get(p + "_lo") else None,
                      float(ovr[p + "_hi"]) if ovr.get(p + "_hi") else None) for p in ("lin", "nl"))
        rep = ovr.get("interval_reported", "n") == "y"
        src = "override"
    else:
        hb = "n" if mt == "error" else "y" if mt != "other" else None
        pair = parse_result(F.get("result_per_class_as_reported", ""), F.get("linear_models", ""), F.get("nonlinear_models", ""))
        rep = interval_reported(F.get("uncertainty_reported", ""))
        src = "parsed"
    if not pair or pair[0][0] is None or pair[1][0] is None or hb is None:
        return ("4" if not rep else "NA"), ("unparsed" if not rep else f"{src}_values_unresolved"), mt
    (lv, ll, lh), (nv, nl_, nh) = pair
    if lv == nv:
        better = "tie"
    else:
        better = "nl" if (nv > lv) == (hb == "y") else "lin"
    if not rep:
        return "4", {"nl": "nl>lin", "lin": "lin>nl", "tie": "tie"}[better], mt
    if None in (ll, lh, nl_, nh):
        return "NA", f"{src}_interval_unresolved", mt
    if max(ll, nl_) <= min(lh, nh):
        return "3", "intervals_overlap", mt
    return ("1" if (nl_ > lh) == (hb == "y") else "2"), "intervals_disjoint", mt


# ---------- row building ----------
def build_b1(extract_dir, tier_of, meta_of, overrides, incl_unclear):
    rows, status, excluded_tier = [], Counter(), Counter()
    for d in load_rows(extract_dir, "1"):
        pm = d.get("pmid", d.get("sid"))
        t = tier_of.get(pm, "untiered")
        status[(d.get("status", "?"), bool(d.get("valid")), t)] += 1
        if not (d.get("status") == "READ" and d.get("valid") is True):
            continue
        if t not in ("core", "supporting") and not (incl_unclear and t == "unclear"):
            excluded_tier[t] += 1
            continue
        F, R, m = d["F"], d["R"], meta_of.get(pm, {})
        fam = F.get("family", "").strip().lower()
        fam_src = "extraction"
        if fam not in FAMILIES:
            fam, fam_src = m.get("pro_family", "").strip().lower(), "pass2_screen"
            if fam not in FAMILIES:
                fam, fam_src = "unassigned", "none"
        code, sub, mt = code_direction(F, overrides.get(("1", d.get("sid", pm))))
        nv, pv = first_num(F.get("n_samples", "")), first_num(F.get("p_features", ""))
        r = dict(sid=d.get("sid"), pmid=pm, tier=t, source=m.get("source", "?"), family=fam, family_source=fam_src,
                 panel="classification" if is_classification(F.get("classification_outcome_flag", "")) else "quantitative",
                 metric_type=mt, overall_rob=rob_b1(R), direction=code, direction_sublabel=sub,
                 split_unit=split_class(F.get("split_unit", "")), external_test=yn(F.get("external_or_shifted_test", "")),
                 preprint="y" if is_preprint(m) else "n", self_benchmark=yn(F.get("self_benchmark", "")),
                 linear_baseline_tuned=yn(F.get("linear_baseline_tuned", "")), fs_inside_folds=yn(F.get("feature_selection_inside_folds", "")),
                 target_in_input=yn(F.get("target_in_input", "")), equal_tuning_rob=R.get("equal_tuning", "unclear"),
                 same_split_rob=R.get("same_split", "unclear"),
                 n=nv, p=pv, n_bin=bin_n(nv), p_bin=bin_p(pv), np_bin=bin_np(nv / pv if nv and pv else None),
                 uncertainty=F.get("uncertainty_reported", ""), other_moderator=F.get("other_moderator_reported", ""),
                 metric=F.get("metric_and_unit", ""), result=F.get("result_per_class_as_reported", ""))
        rows.append(r)
    return rows, status, excluded_tier


def loop_category(s):
    s = s.lower()
    for name, pat in (("bayesian_optimisation", r"bayesian|gaussian process|\bbo\b"), ("active_learning", r"active learning"),
                      ("reinforcement_learning", r"reinforcement"), ("doe_rsm", r"design of experiment|\bdoe\b|response surface|factorial"),
                      ("evolutionary_directed", r"directed evolution|evolution|genetic algorithm"), ("closed_loop_ml", r"closed[- ]loop|iterative|machine learning|ml-")):
        if re.search(pat, s):
            return name
    return "other_or_not_stated"


def readout_class(s):
    s = s.lower()
    return "titre_yield_expression" if re.search(r"titer|titre|yield|expression|productiv|growth|biomass|enzyme activity|activity", s) else \
        "omics" if re.search(r"omics|rna|proteom|metabol|transcript", s) else "other_or_not_stated"


def build_b2(extract_dir, tier_of, meta_of, incl_unclear):
    rows, status, excluded_tier = [], Counter(), Counter()
    for d in load_rows(extract_dir, "2"):
        pm = d.get("pmid", d.get("sid"))
        t = tier_of.get(pm, "untiered")
        status[(d.get("status", "?"), bool(d.get("valid")), t)] += 1
        if not (d.get("status") == "READ" and d.get("valid") is True):
            continue
        if t not in ("core", "supporting") and not (incl_unclear and t == "unclear"):
            excluded_tier[t] += 1
            continue
        F, R, m = d["F"], d["R"], meta_of.get(pm, {})
        rounds = first_num(F.get("n_rounds", ""))
        rows.append(dict(sid=d.get("sid"), pmid=pm, tier=t, source=m.get("source", "?"), preprint="y" if is_preprint(m) else "n",
                         overall_rob=rob_b2(F, R), loop_category=loop_category(F.get("loop_design", "") + " " + F.get("acquisition_rule", "")),
                         real_or_simulated=sim_status(F.get("real_or_simulated", "")), n_rounds=rounds,
                         rounds_bin="not stated" if rounds is None else "1" if rounds < 2 else "2-3" if rounds < 4 else ">=4",
                         random_control=yn(F.get("random_or_baseline_control", "")), model_type_comparison=yn(F.get("model_type_comparison", "")),
                         all_rounds_reported=yn(F.get("all_rounds_reported", "")), readout_class=readout_class(F.get("readout_type", "")),
                         loop_design=F.get("loop_design", ""), per_round_metric=F.get("per_round_metric", ""),
                         surrogate=F.get("surrogate_model_family_and_class", "")))
    return rows, status, excluded_tier


# ---------- synthesis tables ----------
def dir_counts(rs):
    c = Counter(r["direction"] for r in rs)
    return {f"code{k}_{CODE_NAME[k]}": c.get(k, 0) for k in CODES}


def group_table(rows, keys):
    g = defaultdict(list)
    for r in rows:
        g[tuple(r[k] for k in keys)].append(r)
    out = []
    for k in sorted(g):
        rs = g[k]
        out.append({**dict(zip(keys, k)), "n_rows": len(rs), "n_core": sum(r["tier"] == "core" for r in rs),
                    "n_supporting": sum(r["tier"] == "supporting" for r in rs), "n_preprint": sum(r["preprint"] == "y" for r in rs),
                    "n_external_test": sum(r["external_test"] == "y" for r in rs), **dir_counts(rs)})
    return out


def certainty(rs):
    """9.5 mechanical level for one group. Independent papers = distinct pmids (preprint/journal pairs not mapped here)."""
    lowcore = [r for r in rs if r["overall_rob"] == "low" and r["tier"] == "core"]
    dirs = {r["direction"] for r in lowcore if r["direction"] in ("1", "2")}
    papers = len({r["pmid"] for r in lowcore if r["direction"] in ("1", "2")})
    if not lowcore:
        return "very_low" if rs and all(r["overall_rob"] == "high" for r in rs) else "low"
    if all(r["preprint"] == "y" for r in lowcore):
        return "very_low(preprint-only core)"
    if len(dirs) > 1:
        return "very_low(inconsistent)"
    if papers >= 2:
        return "high" if any(r["external_test"] == "y" and r["direction"] in ("1", "2") for r in lowcore) else "moderate"
    return "low"


MODERATORS = ["n_bin", "p_bin", "np_bin", "split_unit", "external_test", "fs_inside_folds", "equal_tuning_rob", "linear_baseline_tuned", "target_in_input", "same_split_rob"]


def moderator_tables(rows):
    cross = []
    for m in MODERATORS:
        g = defaultdict(list)
        for r in rows:
            g[r[m]].append(r)
        for lv in sorted(g, key=str):
            cross.append({"moderator": m, "level": lv, "n_rows": len(g[lv]), **dir_counts(g[lv])})
    cands = []
    for m in MODERATORS:
        for lv in sorted({r[m] for r in rows}, key=str):
            if lv == "not stated":
                continue
            inlv = [r for r in rows if r[m] == lv]
            for d, opp in (("1", "2"), ("2", "1")):
                sup = [r for r in inlv if r["direction"] == d]
                con = [r for r in inlv if r["direction"] == opp]
                lc = [r for r in sup if r["overall_rob"] == "low" and r["tier"] == "core"]
                cands.append(dict(candidate=f"{CODE_NAME[d]} when {m}={lv}", moderator=m, level=lv, direction=d, origin="a_priori",
                                  c1_lowrob_core_consistent=len(lc), c2_contradicting=len(con),
                                  c3_families_in_consistent=len({r["family"] for r in lc}), c4_consistent_with_external=sum(r["external_test"] == "y" for r in lc),
                                  n_consistent_all=len(sup), n_within_uncertainty_in_level=sum(r["direction"] == "3" for r in inlv),
                                  supporting_pmids=";".join(r["pmid"] for r in sup), contradicting_pmids=";".join(r["pmid"] for r in con)))
    cands.sort(key=lambda c: (-c["c1_lowrob_core_consistent"], c["c2_contradicting"], -c["c3_families_in_consistent"], -c["c4_consistent_with_external"], c["candidate"]))
    for i, c in enumerate(cands, 1):
        c["rank"] = i
    post = Counter(r["other_moderator"] for r in rows if r["other_moderator"].lower() not in ("", "not stated", "none"))
    return cross, cands, post


def fit_none(rows, cands):
    """9.7: rows (quantitative panel) that are consistent with no a priori candidate. Candidate consistency = code 1/2 in a level with known moderator."""
    fits = defaultdict(set)
    for c in cands:
        for pm in c["supporting_pmids"].split(";"):
            if pm:
                fits[pm].add(c["candidate"])
    active = {c["candidate"] for c in cands if c["c1_lowrob_core_consistent"] > 0}
    none_all = [r for r in rows if not fits.get(r["pmid"])]
    none_active = [r for r in rows if not (fits.get(r["pmid"], set()) & active)]
    reasons = Counter("direction_" + CODE_NAME[r["direction"]] if r["direction"] not in ("1", "2") else "code1/2_but_all_moderators_not_stated" for r in none_all)
    return len(rows), len(none_all), len(none_active), reasons


def reporting_bias(rows, b1):
    n = len(rows) or 1
    pct = lambda k: f"{k}/{len(rows)} ({100 * k / n:.0f}%)"
    out = [("rows_in_scope", len(rows))]
    if b1:
        out += [("self_benchmark_y", pct(sum(r["self_benchmark"] == "y" for r in rows))),
                ("self_benchmark_not_stated", pct(sum(r["self_benchmark"] == "not stated" for r in rows))),
                ("linear_baseline_untuned(n)", pct(sum(r["linear_baseline_tuned"] == "n" for r in rows))),
                ("linear_baseline_tuned_not_stated", pct(sum(r["linear_baseline_tuned"] == "not stated" for r in rows))),
                ("preprint_rows", pct(sum(r["preprint"] == "y" for r in rows))),
                ("journal_rows", pct(sum(r["preprint"] == "n" for r in rows))),
                ("FLAG preprint_vs_journal_discrepancy", "cannot compute: needs search/study_map.tsv pairing (not an allowed input here)"),
                ("FLAG non_publication_of_negative_nonlinear", "cannot compute from extraction; needs registry/funnel data")]
    else:
        out += [("all_rounds_reported_n", pct(sum(r["all_rounds_reported"] == "n" for r in rows))),
                ("all_rounds_reported_not_stated", pct(sum(r["all_rounds_reported"] == "not stated" for r in rows))),
                ("preprint_rows", pct(sum(r["preprint"] == "y" for r in rows)))]
    return out


def write_tsv(path, rows, cols=None):
    cols = cols or (list(rows[0].keys()) if rows else ["(empty)"])
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, cols, delimiter="\t", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def md_table(rows, cols=None):
    if not rows:
        return "(none)\n"
    cols = cols or list(rows[0].keys())
    return "\n".join(["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)] + ["| " + " | ".join(str(r.get(c, "")) for c in cols) + " |" for r in rows]) + "\n"


def status_table(branch, status, ids_total, seen):
    rows = [{"branch": branch, "status": s, "valid": v, "tier": t, "n": n} for (s, v, t), n in sorted(status.items(), key=str)]
    rows.append({"branch": branch, "status": "PENDING_not_yet_written", "valid": "", "tier": "all", "n": max(ids_total - seen, 0)})
    return rows


def run(a):
    os.makedirs(a.outdir, exist_ok=True)
    ovr = {}
    if a.direction_overrides:
        ovr = {(r["branch"], r["sid"]): r for r in csv.DictReader(open(a.direction_overrides), delimiter="\t")}
    t1, m1 = load_meta(a.extract_dir, a.pass2_dir, "1")
    t2, m2 = load_meta(a.extract_dir, a.pass2_dir, "2")
    r1, st1, ex1 = build_b1(a.extract_dir, t1, m1, ovr, a.include_unclear_tier)
    r2, st2, ex2 = build_b2(a.extract_dir, t2, m2, a.include_unclear_tier)
    O = lambda f: os.path.join(a.outdir, f)
    write_tsv(O("rows_b1.tsv"), r1)
    write_tsv(O("rows_b2.tsv"), r2)
    seen1, seen2 = sum(st1.values()), sum(st2.values())
    write_tsv(O("status_counts.tsv"), status_table("1", st1, len(t1), seen1) + status_table("2", st2, len(t2), seen2))
    inc = Counter((b, r["tier"], r["source"]) for b, rs in (("1", r1), ("2", r2)) for r in rs)
    write_tsv(O("included_by_branch_tier_source.tsv"), [{"branch": b, "tier": t, "source": s, "n_read_valid": n} for (b, t, s), n in sorted(inc.items())])

    quant = [r for r in r1 if r["panel"] == "quantitative"]
    write_tsv(O("b1_groups_family_metric_rob.tsv"), group_table(r1, ["panel", "family", "metric_type", "overall_rob"]))
    write_tsv(O("b1_groups_family_split_rob.tsv"), group_table(r1, ["panel", "family", "split_unit", "overall_rob"]))
    write_tsv(O("b1_external_test_rows.tsv"), [r for r in r1 if r["external_test"] == "y"])
    gt = group_table(r1, ["panel", "family", "metric_type", "overall_rob"])
    cert_rows = []
    for g in gt:
        rs = [r for r in r1 if all(r[k] == g[k] for k in ("panel", "family", "metric_type", "overall_rob"))]
        grp_all = [r for r in r1 if all(r[k] == g[k] for k in ("panel", "family", "metric_type"))]
        lowcore = [r for r in grp_all if r["overall_rob"] == "low" and r["tier"] == "core"]
        cert_rows.append({k: g[k] for k in ("panel", "family", "metric_type")} | {"n_rows_all_rob": len(grp_all), "n_lowrob_core": len(lowcore),
                          "preprint_only_core_label": "preprint-only Core evidence" if lowcore and all(r["preprint"] == "y" for r in lowcore) else "",
                          "certainty": certainty(grp_all)})
    cert_rows = [dict(t) for t in sorted({tuple(c.items()) for c in cert_rows})]
    write_tsv(O("b1_certainty_by_group.tsv"), cert_rows)
    cross, cands, post = moderator_tables(quant)
    write_tsv(O("b1_moderator_x_direction.tsv"), cross)
    cand_cols = ["rank", "candidate", "origin", "c1_lowrob_core_consistent", "c2_contradicting", "c3_families_in_consistent", "c4_consistent_with_external",
                 "n_consistent_all", "n_within_uncertainty_in_level", "supporting_pmids", "contradicting_pmids"]
    write_tsv(O("b1_candidates_ranked.tsv"), cands, cand_cols)
    write_tsv(O("b1_posthoc_moderators.tsv"), [{"other_moderator_text": k, "n": v, "origin": "post_hoc"} for k, v in post.most_common()])
    nq, nnone, nnone_act, reasons = fit_none(quant, cands)
    rb1, rb2 = reporting_bias(r1, True), reporting_bias(r2, False)
    write_tsv(O("reporting_bias_inputs.tsv"), [{"branch": "1", "item": k, "value": v} for k, v in rb1] + [{"branch": "2", "item": k, "value": v} for k, v in rb2])

    # branch 2
    write_tsv(O("b2_groups_loop_rob.tsv"), [{**dict(zip(["loop_category", "real_or_simulated", "overall_rob"], k)), "n_rows": n,
               "n_core": sum(r["tier"] == "core" for r in r2 if (r["loop_category"], r["real_or_simulated"], r["overall_rob"]) == k)}
               for k, n in sorted(Counter((r["loop_category"], r["real_or_simulated"], r["overall_rob"]) for r in r2).items())])
    b2d = [{"feature": f, "level": lv, "n": n} for f in ("loop_category", "rounds_bin", "random_control", "real_or_simulated", "model_type_comparison",
                                                          "all_rounds_reported", "readout_class", "overall_rob", "tier")
           for lv, n in sorted(Counter(r[f] for r in r2).items())]
    write_tsv(O("b2_design_categories.tsv"), b2d)

    flags = [
        "Direction codes 1-3 need per-class numbers and intervals; extraction holds them only as free text. Regex parser used; unparsable rows are code NA (unresolved), not guessed. Supply --direction-overrides to resolve.",
        "Extraction field 'family' is 'not stated' for most rows; fallback = family from the pass-2 pro screen verdict (family_source column). Rows with neither: family 'unassigned'.",
        "noise moderator (sec 9A list): no extraction field; cannot compute. 'shift' = external_or_shifted_test; 'leakage' = feature_selection_inside_folds + same_split RoB; tuning parity = equal_tuning RoB + linear_baseline_tuned.",
        "n, p, n/p: first number parsed from free text (best effort; may pick a wrong number). Bin cut-offs fixed here (n: 100/1000; p: 1000/10000; n/p: 1/10), not 'threshold reported by authors' (cannot compute mechanically).",
        "Candidate consistency: only codes 1/2 count as consistent/contradicting; code 3 (within uncertainty) is listed separately, code 4/NA never interpreted. Criterion 1 counts low-RoB Core rows; criterion 2 counts contradicting rows of any RoB/tier. Criteria 3/4 use the criterion-1 rows.",
        "Sec 9.7: a code-1/2 row with any known moderator level fits a candidate by construction; the count is reported as defined but is near-trivial. A second count excludes candidates with zero low-RoB Core support.",
        "Branch 2 'domain' (sec 9.1) and 'outcome improvement' are not structured extraction fields: domain approximated by readout_class; per_round_metric/loop_design text kept in rows_b2.tsv only.",
        "Preprint flag: journal name (bioRxiv, medRxiv, arXiv, Research Square, Preprints, SSRN) or bioRxiv-style DOI from pass-2 records. Preprint<->journal pairing (study_map) not available: duplicated studies not merged, so 'independent papers' = distinct PMIDs.",
        "Tier 'unclear' (pro uncertain) excluded from all synthesis tables unless --include-unclear-tier; counted below.",
        "Classification-outcome rows form a separate panel (panel column); candidates/moderator/9.7 use the quantitative panel only.",
        "Certainty (9.5) is a mechanical reading of the proposed levels (unconfirmed protocol rule).",
    ]
    ref = [l.rstrip() for l in open(a.ref_result)] if os.path.exists(a.ref_result) else []
    tc = open(os.path.join(a.pass2_dir, "tier_counts.tsv")).read().strip().splitlines() if os.path.exists(os.path.join(a.pass2_dir, "tier_counts.tsv")) else []
    S = ["# SUMMARY (facts only; generated by scripts/bridge_synthesis.py, seed %s; extraction still running)\n" % a.seed,
         "## Extraction status (all rows in extract dirs; PENDING = in pmids list, no json yet)\n", md_table(status_table("1", st1, len(t1), seen1) + status_table("2", st2, len(t2), seen2)),
         f"Excluded from synthesis by tier (READ valid, tier not core/supporting): B1 {dict(ex1)}, B2 {dict(ex2)}\n",
         "## Included (READ, valid, tier core|supporting) by branch/tier/source\n", md_table([{"branch": b, "tier": t, "source": s, "n": n} for (b, t, s), n in sorted(inc.items())]),
         f"B1 total {len(r1)} (quantitative {len(quant)}, classification panel {len(r1) - len(quant)}); B2 total {len(r2)}\n",
         "## Flow numbers given (full_pass2/tier_counts.tsv)\n", "```\n" + "\n".join(tc) + "\n```\n",
         "## Reference sample (given, full_ref/RESULT.md, flash vs reference 'all' rows)\n", "```\n" + "\n".join(l for l in ref if l.startswith("| all |")) + "\n```\n",
         "## Branch 1 direction counts, by pre-defined group (family x metric type x RoB); never pooled across groups\n", md_table(gt, ["panel", "family", "metric_type", "overall_rob", "n_rows", "n_core", "n_supporting", "n_preprint", "n_external_test"] + list(dir_counts([]).keys())),
         "## Branch 1 overall direction totals (descriptive inventory of coding, not a cross-group count)\n", md_table([{**dir_counts(r1)}]),
         "## Overall RoB (B1)\n", md_table([{"rob": k, "n": v} for k, v in sorted(Counter(r["overall_rob"] for r in r1).items())]),
         "## Certainty per group (family x metric type; sec 9.5)\n", md_table(cert_rows),
         f"## External-test rows (B1): {sum(r['external_test'] == 'y' for r in r1)}; preprint rows: {sum(r['preprint'] == 'y' for r in r1)}\n",
         "## Candidate hypotheses (a priori moderator x direction), top 15 of %d\n" % len(cands), md_table(cands[:15], cand_cols[:9]),
         f"## Sec 9.7: quantitative-panel rows {nq}; fit NO candidate: {nnone}; fit no candidate with low-RoB Core support: {nnone_act}; reasons (no-candidate set): {dict(reasons)}\n",
         f"Post hoc moderator texts (other_moderator_reported): {len(post)} distinct\n",
         "## Reporting-bias inputs\n", md_table([{"branch": "1", "item": k, "value": v} for k, v in rb1] + [{"branch": "2", "item": k, "value": v} for k, v in rb2]),
         "## Direction codes: parsed vs unresolved (B1)\n", md_table([{"direction_sublabel": k, "n": v} for k, v in sorted(Counter(r["direction_sublabel"] for r in r1).items())]),
         "## Branch 2 design categories\n", md_table(b2d),
         "## FLAGS (fields not computable or approximated)\n", "\n".join(f"- {f}" for f in flags) + "\n"]
    open(O("SUMMARY.md"), "w").write("\n".join(S))
    LOG.info("B1 included %d, B2 included %d; written %s", len(r1), len(r2), a.outdir)
    return dict(b1=r1, b2=r2, cands=cands, status1=st1, status2=st2, fit=(nq, nnone, nnone_act))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--extract-dir", default="handoff/bridge/full_extract")
    ap.add_argument("--pass2-dir", default="handoff/bridge/full_pass2")
    ap.add_argument("--ref-result", default="handoff/bridge/full_ref/RESULT.md")
    ap.add_argument("--outdir", default="handoff/bridge/full_synth")
    ap.add_argument("--direction-overrides")
    ap.add_argument("--include-unclear-tier", action="store_true")
    ap.add_argument("--seed", type=int, default=20261201)
    a = ap.parse_args(argv)
    os.makedirs("logs", exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", handlers=[logging.FileHandler("logs/bridge_synthesis.log"), logging.StreamHandler()])
    run(a)


if __name__ == "__main__":
    main()
