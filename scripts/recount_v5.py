"""Recount all headline counts of REVIEW_DRAFT_v5 from the inventory records,
and hold the matched linear vs non-linear classification (v6 master table).

Inputs : handoff/inventory/out/*.json (129 records), handoff/inventory/shortlist155.json
Outputs: handoff/v6/recount.json ; counts printed to stdout.
Run    : python3 scripts/recount_v5.py

Matched contrast = same inputs, same held-out samples, and BOTH a linear parametric
arm and a non-linear parametric arm actually evaluated by the study.
Model classes: mRNA-proxy | linear parametric | non-linear parametric |
neighbour-based (Seurat anchors, kNN, WNN). Proxy-only or neighbour-only
comparators do not make a matched contrast. Kernel ridge counts by its kernel
(38438709 KRR_new = RBF, checked in public code -> non-linear).
"""
import json
import glob
import os
import re
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "handoff", "inventory", "out")
SHORTLIST = os.path.join(ROOT, "handoff", "inventory", "shortlist155.json")
RESULT = os.path.join(ROOT, "handoff", "v6", "recount.json")

# Numbers stated in docs/REVIEW_DRAFT_v5.md (sections 4, 5, 6) for comparison.
DRAFT = {
    "shortlisted": 155, "read": 129, "unread": 26,
    "relevant": 86, "relevant_yes": 32, "relevant_partly": 54, "not_relevant": 43,
    "bulk": 50, "single_cell": 34, "both": 2,
    "tier_A": 2, "tier_B": 2, "tier_C": 82,
}
# EVIDENCE_NOTES_v2 Addendum A and earlier state notes report 85 relevant (32 yes, 53 partly).
NOTES_ADDENDUM_A_RELEVANT = 85

# ---- matched linear vs non-linear contrasts (one entry per record) ----------
# delta = best non-linear arm minus best linear parametric arm, in the paper's metric,
# oriented so that POSITIVE = non-linear better (error metrics sign-flipped).
# None = no numeric value in the record/text.
MATCHED = {
    # bulk
    "18159940": dict(dt="bulk", delta=None, metric="Spearman across genes",
                     direction="within_uncertainty"),
    "24045772": dict(dt="bulk", delta=None, metric="correlation across genes (out-of-fold)",
                     direction="linear_better"),
    "24510099": dict(dt="bulk", delta=None, metric="10-fold CV R2 across genes",
                     direction="linear_better"),
    "24564391": dict(dt="bulk", delta=[("protein, whole transcript", 0.71 - 0.70)],
                     metric="correlation across genes (median of 100 splits)",
                     direction="within_uncertainty"),
    "32710834": dict(dt="bulk", delta=[("breast", 0.5052 - 0.4324), ("ovarian", 0.5284 - 0.5036)],
                     metric="per-protein Pearson across test patients (mean over proteins)",
                     direction="nonlinear_better (breast); within_uncertainty (ovarian)"),
    "36356032": dict(dt="bulk", delta=None, metric="per-protein Pearson across samples (median)",
                     direction="within_uncertainty"),
    "39026798": dict(dt="bulk", delta=None, metric="per-protein R2 (validation set)",
                     direction="nonlinear_better"),
    "39240541": dict(dt="bulk", delta=None, metric="per-protein Spearman across cell lines",
                     direction="within_uncertainty"),
    "41195419": dict(dt="bulk", delta=None, metric="LOOCV MSE",
                     direction="linear_better"),
    "42747208": dict(dt="bulk", delta=[("with self transcript", 0.58 - 0.64),
                                       ("without self transcript", 0.49 - 0.54)],
                     metric="per-gene Pearson across samples (median)",
                     direction="linear_better"),
    # both data types in one paper; both arms matched
    "41816284": dict(dt="both", delta=[("single-cell PBMC, DeepGxP vs LR", 0.576 - 0.220)],
                     metric="per-protein Pearson (bulk: across samples; sc: across cells, median)",
                     direction="nonlinear_better"),
    # single-cell
    "34550730": dict(dt="single_cell", delta=[("median AUC, lower bound", 0.88 - 0.71),
                                              ("median AUC, upper bound", 0.89 - 0.71)],
                     metric="per-marker AUC (median over markers)",
                     direction="nonlinear_better"),
    "37798250": dict(dt="single_cell", delta=[("HSPC", 0.593 - 0.560), ("Myeloid", 0.819 - 0.772),
                                              ("PBMC", 0.448 - 0.387)],
                     metric="Pearson on test cells (aggregation not stated), in-distribution",
                     direction="nonlinear_better"),
    "38438709": dict(dt="single_cell", delta=[("NeurIPS GEX2ADT, RMSE", -(0.3579 - 0.3831))],
                     metric="RMSE on official test set (sign flipped: positive = non-linear lower error)",
                     direction="nonlinear_better"),
    "40404617": dict(dt="single_cell", delta=[("mean MAE over proteins", -(0.10 - 0.11))],
                     metric="MAE (sign flipped)",
                     direction="within_uncertainty"),
    "42021407": dict(dt="single_cell", delta=None, metric="per-protein Pearson across cells",
                     direction="within_uncertainty"),
}

# Relevant records that looked like candidates but are NOT matched, with reason.
NOT_MATCHED_REASON = {
    "24532840": "linear arm = published Tuller coefficients, not refit on the same split",
    "20739923": "linear regression only in Supplementary S4; held-out split for it not verifiable",
    "27434306": "GLM vs MARS only in S1 File; no held-out split stated (GCV / in-sample R2)",
    "27434306_": "",
    "19447782": "linear numbers copied from earlier work, not run on same split",
    "21687592": "linear numbers copied from earlier work, not run on same split",
    "31410451": "comparator is mRNA proxy only (no linear parametric arm)",
    "31870366": "comparator is mRNA proxy only (no linear parametric arm)",
    "30346651": "mRNA proxy vs RF with extra features (inputs differ)",
    "39333715": "in-sample BIC model selection; held-out PTR confounded",
    "40787642": "simulation only",
    "31101858": "no model comparison",
    "38483032": "Seurat only (neighbour-based), called linear by authors",
    "34620862": "CCA + kNN only (neighbour-based)",
    "35969737": "linear only in simulation",
    "37359727": "unsupervised SVD, no train/test split",
    "42583200": "'best linear predictor' undefined; its KRR (Guanlab) is RBF = non-linear",
    "40909507": "linear only",
    "39131290": "no linear arm",
}
NOT_MATCHED_REASON.pop("27434306_")


def val(x):
    """Return the scalar value of a schema field ({value|answer: ...} or plain)."""
    if isinstance(x, dict):
        return x.get("value", x.get("answer"))
    return x


def first_token(s):
    s = "" if s is None else str(s)
    m = re.match(r"\s*([A-Za-z_]+)", s)
    return m.group(1).lower() if m else "missing"


def main():
    records = {}
    for p in sorted(glob.glob(os.path.join(OUT_DIR, "*.json"))):
        r = json.load(open(p))
        records[os.path.basename(p)[:-5]] = (r, os.path.relpath(p, ROOT))

    shortlist = json.load(open(SHORTLIST))
    sl_ids = {re.sub(r"\D", "", e.get("citekey", "")) for e in shortlist}
    read_ids = set(records)
    flags = []

    rel = Counter()
    rel_ids = []
    for pid, (r, _) in records.items():
        v = first_token(val(r.get("is_relevant")))
        rel[v] += 1
        if v in ("yes", "partly"):
            rel_ids.append(pid)
    used_answer = [pid for pid, (r, _) in records.items()
                   if isinstance(r.get("is_relevant"), dict) and "value" not in r["is_relevant"]]

    dt = Counter(first_token(val(records[p][0].get("data_type"))) for p in rel_ids)
    direction = Counter(first_token(val(records[p][0].get("direction"))) for p in rel_ids)
    tier = Counter(first_token(val(records[p][0].get("comparability_tier")))[:1].upper()
                   for p in rel_ids)
    tier_ids = {t: sorted(p for p in rel_ids
                          if first_token(val(records[p][0].get("comparability_tier")))[:1].upper() == t)
                for t in ("A", "B")}

    # matched classification over all relevant records
    matched = {p: MATCHED[p] for p in MATCHED if p in rel_ids}
    for p in MATCHED:
        if p not in rel_ids:
            flags.append(f"matched id {p} is not a relevant record")
    m_dt = Counter(MATCHED[p]["dt"] for p in matched)
    # a 'both' paper contributes one matched contrast to each data type
    m_bulk_any = sum(1 for p in matched if MATCHED[p]["dt"] in ("bulk", "both"))
    m_sc_any = sum(1 for p in matched if MATCHED[p]["dt"] in ("single_cell", "both"))
    for p in matched:
        rec_dt = first_token(val(records[p][0].get("data_type")))
        if rec_dt != MATCHED[p]["dt"]:
            flags.append(f"{p}: data_type in record '{rec_dt}' != table '{MATCHED[p]['dt']}'")
    # safety net: relevant, unclassified, but record claims a direction
    unexplained = []
    for p in rel_ids:
        if p in MATCHED or p in NOT_MATCHED_REASON:
            continue
        d = first_token(val(records[p][0].get("direction")))
        if d not in ("no_comparison",):
            unexplained.append((p, d))

    # contradictions against the draft
    def cmp(name, got):
        if DRAFT[name] != got:
            flags.append(f"draft {name}={DRAFT[name]} but records give {got}")

    cmp("relevant", len(rel_ids))
    cmp("relevant_yes", rel["yes"])
    cmp("relevant_partly", rel["partly"])
    cmp("not_relevant", len(records) - len(rel_ids))
    cmp("bulk", dt["bulk"]); cmp("single_cell", dt["single_cell"]); cmp("both", dt["both"])
    cmp("tier_A", tier["A"]); cmp("tier_B", tier["B"]); cmp("tier_C", tier["C"])
    cmp("read", len(read_ids)); cmp("shortlisted", len(sl_ids))
    cmp("unread", len(sl_ids - read_ids))
    if len(rel_ids) != NOTES_ADDENDUM_A_RELEVANT:
        flags.append(f"EVIDENCE_NOTES Addendum A / STATE.md say {NOTES_ADDENDUM_A_RELEVANT} relevant "
                     f"(32 yes, 53 partly); records give {len(rel_ids)} "
                     f"({rel['yes']} yes, {rel['partly']} partly)")
    if read_ids - sl_ids:
        flags.append(f"{len(read_ids - sl_ids)} read records not in shortlist155: "
                     f"{sorted(read_ids - sl_ids)}")
    both_ids = sorted(p for p in rel_ids
                      if first_token(val(records[p][0].get("data_type"))) == "both")
    hanhart_dt = first_token(val(records["38438709"][0].get("data_type")))
    if hanhart_dt != "single_cell" or "38438709" in both_ids:
        flags.append(f"Hanhart 2024 (38438709) data_type is '{hanhart_dt}', draft counts it as single-cell")
    print(f"check: Hanhart 38438709 data_type={hanhart_dt}; relevant 'both' ids={both_ids}")

    out = {
        "funnel": {"shortlisted": len(sl_ids), "read": len(read_ids),
                   "unread": len(sl_ids - read_ids),
                   "read_not_in_shortlist": sorted(read_ids - sl_ids)},
        "relevance": {"relevant": len(rel_ids), "yes": rel["yes"], "partly": rel["partly"],
                      "not_relevant": len(records) - len(rel_ids),
                      "raw_counts": dict(rel), "records_using_answer_key": used_answer},
        "relevant_by_data_type": dict(dt),
        "relevant_by_direction": dict(direction),
        "relevant_by_tier": dict(tier), "tier_A_ids": tier_ids["A"], "tier_B_ids": tier_ids["B"],
        "matched": {"X": len(matched), "of_relevant": len(rel_ids),
                    "by_data_type": dict(m_dt),
                    "bulk_including_both": m_bulk_any, "single_cell_including_both": m_sc_any,
                    "ids": {p: {**MATCHED[p], "record": records[p][1]} for p in sorted(matched)},
                    "with_numeric_delta": sorted(p for p in matched if MATCHED[p]["delta"])},
        "not_matched_candidates": NOT_MATCHED_REASON,
        "unexplained_relevant_with_direction": unexplained,
        "draft_v5_numbers": DRAFT,
        "flags": flags,
    }
    os.makedirs(os.path.dirname(RESULT), exist_ok=True)
    json.dump(out, open(RESULT, "w"), indent=1)

    print(f"funnel: shortlisted {len(sl_ids)} / read {len(read_ids)} / unread {len(sl_ids - read_ids)}")
    print(f"relevant {len(rel_ids)} (yes {rel['yes']}, partly {rel['partly']}); "
          f"not relevant {len(records) - len(rel_ids)}")
    print("relevant by data type:", dict(dt))
    print("relevant by direction:", dict(direction))
    print("relevant by tier:", dict(tier), "A:", tier_ids["A"], "B:", tier_ids["B"])
    print(f"MATCHED X = {len(matched)} of {len(rel_ids)}: {dict(m_dt)} "
          f"(bulk incl. both {m_bulk_any}, single-cell incl. both {m_sc_any}); "
          f"with numeric delta: {len(out['matched']['with_numeric_delta'])}")
    print("unexplained relevant records with a direction:", unexplained)
    print("FLAGS:")
    for f in flags:
        print("  -", f)
    print("wrote", os.path.relpath(RESULT, ROOT))


if __name__ == "__main__":
    main()
