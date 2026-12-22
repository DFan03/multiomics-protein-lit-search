#!/usr/bin/env python3
"""Build handoff/recount/recount_v2.tsv from recount.tsv (v1 kept untouched) + audit overrides
(changes/review/handoff/recount_audit.md) + second-reader JSON. No randomness. Log: logs/recount_v2_build.log.
Every evidence/linear quote is checked as a whitespace-normalised substring of the source text."""
import csv, json, logging, re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V1 = ROOT / "handoff/recount/recount.tsv"
V2 = ROOT / "handoff/recount/recount_v2.tsv"
SEL = ROOT / "handoff/select/SELECTION.tsv"
SR = ROOT / "handoff/recount/second_reader"
LABELS = ["win non-linear", "mixed", "no_linear_comparator", "pending_verification", "ineligible_review", "context_only"]
SR2LABEL = {"win_nonlinear": "win non-linear", "mixed": "mixed", "tie": "tie", "linear_better": "linear better",
            "no_linear_comparator": "no_linear_comparator", "pending_verification": "pending_verification",
            "ineligible_review": "ineligible_review", "context_only": "context_only"}
SEP = " || "
CMN = "search/ft/37798250.txt"
# --- overrides: key -> column -> value (everything else copied from v1) ---
O = {
 "wang2026dgat": dict(new_stratum="single-omics at test (mRNA in; protein layer used only in training)",
    stratum_basis="42168176.txt: 'spatial protein inference can be performed by passing mRNA profiles of ST data through the pretrained mRNA encoder'; reader c1 counted training layers",
    linear_quote_source="handoff/recount/sources/pubmed_38438709.txt",
    tuning_note="scLinear retrained on same spatial CITE-seq sets (text); hyperparameter tuning of scLinear not verified; linear class from external abstract (Hanhart 2024), not DGAT text"),
 "hu2024benchmarking": dict(new_verdict="pending_verification", new_stratum="single-omics at test (RNA in)",
    stratum_basis="HANDCHECK_NEW3: input = scRNA-seq only", tuning_note="n/a (benchmark; Hu text never says 'linear'; SVD-based != stated linear decoder)",
    notes="PENDING: SVD-based Guanlab-dengkw/LS_Lab estimator family unstated; needs methods check of those entries (section 3: two readers + third look). Second reader called it win non-linear via RI ranks (totalVI 10, scArches 7 vs Guanlab-dengkw 6) assuming SVD=linear; first reader pending. Third look: SVD-based is not in section 3's linear list without a stated linear decoder -> stays pending."),
 "wang2026t2pdecoder": dict(new_stratum="single-omics at test (RNA in)", stratum_basis="42277023.txt: RNA in, protein out",
    metric_unit="SCC; Fig 2j legend n=4792 (validation/training), n=79 (CITE-GBM): per-protein most likely, not stated explicitly",
    evidence_quote=SEP.join(["the Lasso model exhibited profound overfitting in high-dimensional biological data. It achieved near-perfect training performance (median SCC = 0.988) but collapsed on the validation set (median SCC = 0.399) and the independent CITE-seq GBM single-cell test data (median SCC = 0.063).",
        "T2Pdecoder exhibited more stable performance across all evaluations, achieving a median SCC of 0.465 on the validation set and 0.452 on the CITE-seq GBM dataset (Fig. 2j )."]),
    tuning_note="Lasso: sklearn defaults except alpha=0.01 (untuned); trained on paired bulk only (n=296) whereas T2Pdecoder also uses unpaired proteomics; validation effect size T2P vs Lasso 0.061 (0.055-0.066), small; Lasso SCC 0.399 verified in text",
    notes="Lasso median SCC 0.399 (validation) VERIFIED in source; ensemble (DREAM winner) 0.431, T2Pdecoder 0.465. Lasso CITE-GBM 0.063 vs T2P 0.452. Training SCC Lasso 0.988 (overfit)."),
 "zhao2026sequence": dict(new_verdict="no_linear_comparator", new_stratum="single-omics at test (transcriptome in)", stratum_basis="second reader + text",
    seurat_step="WNN (text: 'weighted-nearest neighbor graphs'); which Seurat step was run for the comparator is not stated; no ridge/regression step mentioned; 0 hits for 'anchor'"),
 "pmid36459654": dict(new_verdict="no_linear_comparator",
    new_stratum="multi-omics at test for the DOGMA-seq trimodal task (RNA + ATAC peaks -> protein); single-omics (RNA) for CBMC/REAP external tasks",
    stratum_basis="36459654.txt: 'evaluated by imputing each modality given the other modalities' (DOGMA-seq); target protein not in input; second reader agrees multi (RNA+ATAC)",
    seurat_step="WNN with multimodal anchor transfer (c3: 'Seurat v4's WNN with multimodal anchor transfer'); 3-WNN for DOGMA; no ridge/regression step",
    notes="UINMF (linear factorisation) used for integration/visualisation only, never as a protein predictor. Seurat WNN/anchor = non-parametric, never linear (section 3)."),
 "xu2022evaluation": dict(new_stratum="single-omics at test (RNA features in)", stratum_basis="reader tier 2",
    tuning_note="not verified (baselineEN is elastic net; tuning of non-linear models differs by model)"),
 "pmid32710834": dict(new_stratum="multi-omics at test (copy number + transcript level in)", stratum_basis="32710834.txt: 'participants are given gene copy numbers and transcript levels to predict protein levels'; confirmed HANDCHECK_NEW3 C1",
    evidence_quote="linear models and penalized linear regres- sion performed worse than ensemble methods in the prediction of protein levels (Wilcoxon test p < 0.05 )",
    linear_quote="linear models and penalized linear regres- sion performed worse than ensemble methods in the prediction of protein levels",
    tuning_note="crowdsourced team submissions: features, priors, tuning heterogeneous; not a same-split controlled comparison",
    notes="Direct linear-vs-ensemble result quote (replaces v1 top-team-vs-proxy quote, which compares with an mRNA proxy). Same paper: 'Most performing teams ... preferred linear over non-linear models' and top team used random forest; observational, team-level; Wilcoxon p<0.05 only (no effect size in text)."),
 "pmid37434182": dict(new_stratum="single-omics at test (gene expression in; protein task)", stratum_basis="37434182.txt: 'infer protein expression from gene expression'; source gene+protein in training, target gene only; second reader agrees",
    tuning_note="MOFA+ tuning not verified"),
 "lakkis2023multiuse": dict(new_verdict="no_linear_comparator", new_stratum="single-omics at test (RNA in)", stratum_basis="text",
    evidence_quote=SEP.join(["Despite this, sciPENN clearly outperformed totalVI in both correlation and RMSE with the truth.",
        "For CD16, sciPENN’s metric was 27.4 while totalVI’s was just 2.34 and Seurat 4’s was 50.8."]),
    seurat_step="Seurat 4 (Hao 2021, ref 7); step not named in text (0 hits for anchor/WNN/ridge/regression)",
    notes="Results quotes compare sciPENN with totalVI (non-linear) and Seurat 4 (non-parametric) only; the string 'linear' occurs 0 times in the source (programmatic count), so no linear comparator."),
 "gayoso2021totalvi": dict(new_verdict="context_only", new_stratum="context tier (target protein is model input at test); NOT a Tier D stratum",
    stratum_basis="protocol 4.4: target-in-input -> context; c1: 'The input to totalVI consists of the matrices of RNA and protein unique molecular identifier (UMI) counts'; held-out cells are conditioned on their own observed data",
    notes="Direct FA-vs-totalVI result exists but only as qualitative/metric claim (MAE and calibration error; no numbers in text) under target-in-input. Not a Tier D verdict. Second reader called no_linear_comparator (missed that FA was only tested with protein in input). Third look: context_only."),
 "minoura2021scmm": dict(new_verdict="no_linear_comparator", new_stratum="single-omics at test (transcriptome in)", stratum_basis="text",
    seurat_step="anchor transfer + MapQuery (Methods: 'anchors between PBMC training data and BMNC data were calculated, and prediction was performed with the MapQuery function'); no ridge/regression step; WNN only for latent embeddings",
    notes="Authors call Seurat 'generalized linear model'/'linear model' in Introduction/Discussion (authors' wording; Methods show anchor transfer = non-parametric, section 3). Probable origin of old 'linear baseline' label."),
 "pmid34179082": dict(new_verdict="ineligible_review", new_stratum="not applicable (review)", stratum_basis="review"),
 "zhou2020surface": dict(new_verdict="no_linear_comparator", new_stratum="single-omics at test (RNA in)", stratum_basis="text",
    seurat_step="Seurat v3 anchor transfer (explicit, Methods 'Seurat anchor-transfer analysis'); no ridge/regression step"),
 "fu2025benchmarking": dict(new_verdict="pending_verification", new_stratum="single-omics at test (scRNA in) within multi-omics benchmark (unverified)",
    stratum_basis="panel not named in text",
    notes="PENDING: the five-method ADT imputation panel of Fig 6d is not named in the text (grep: no list near 'five methods that support imputation'); MOFA+ membership unknown. Second reader listed MIDAS/StabMap/scVAEIT/sciPENN/totalVI and called no_linear_comparator, but that list is NOT supported by the text. Needs Fig 6d / supplement check. Preprint text."),
 "pmid37798250": dict(new_stratum="single-omics at test (RNA in)", stratum_basis="text",
    evidence_quote=SEP.join(["CROSSMODAL NET 0.593 0.259 0.819 0.249 MLP+MSE 0.561 0.140 0.792 0.160 MLP+NLC 0.490 0.316 0.560 0.670 LIGHT GBM 0.575 0.259 0.791 0.151 LINEAR REG . 0.559 0.269 0.745 0.301 RIDGE REG . 0.560 0.268 0.772 0.304",
        "CROSSMODAL NET 0.564 0.268 0.246 0.382 MLP+MSE 0.511 0.134 0.093 0.202 MLP+NLC 0.549 0.260 0.150 0.372 LIGHT GBM 0.554 0.267 0.098 0.829 LINEAR REG . 0.534 0.282 0.102 0.910 RIDGE REG . 0.535 0.281 0.105 0.862",
        "Our result indicates that Crossmodal- Net is capable of attaining the highest Pearson correlation coefficient of all methods."]),
    metric_unit="Pearson CORR and MSE (reported separately; columns HSPC / myeloid; unit not stated)",
    tuning_note="linear/ridge: scikit-learn default hyperparameters; LightGBM tuned by randomized CV, MLP by Ray (asymmetric tuning); preprint",
    notes="Table 1 (in-distribution) and Table 2 (OOD) values VERIFIED as substrings of source. CrossmodalNet beats linear and ridge on CORR and MSE in all 8 cells (HSPC CORR 0.593 vs 0.559/0.560, gain 0.034; myeloid 0.819 vs 0.745/0.772). v1 note placed OOD myeloid 0.246 vs 0.102 in Table 1; it is Table 2. Old 'mixed' likely reflects MLP+MSE/LightGBM having lower MSE than CrossmodalNet (non-linear vs non-linear); linear comparison itself is a win. Gain is small in HSPC."),
}
PREPRINT = {"pmid37798250": "bioRxiv preprint (not peer reviewed)", "fu2025benchmarking": "preprint version of text"}

# Design group = layers used to TRAIN x layers available at TEST (user decision 2026-11-09: training-time fusion is relevant,
# so multi-train/single-test papers form their own group instead of being folded into single-omics).
# train side: reader tier 1 (>=2 layers in the model) = multi; tier 2 = single (not individually re-verified for all papers).
TEST_MULTI = {"pmid32710834": "multi", "pmid36459654": "multi (partial: DOGMA task only)"}
def design_group(k, tier_k, stratum):
    if stratum.startswith("context"): return "context (target in input)"
    if stratum.startswith("not applicable"): return "n/a (review)"
    tr = "multi" if tier_k == "1" else "single"
    te = "multi" if k in TEST_MULTI else "single"
    return {("multi", "multi"): "MM: multi-omics train, multi-omics test",
            ("multi", "single"): "MS: multi-omics train, single-omics test",
            ("single", "single"): "SS: single-omics train, single-omics test"}[(tr, te)]

def norm(s): return re.sub(r"\s+", " ", s).strip()

def quote_check(rec, qcol, scol):
    """OK if every ' || '-separated quote is a normalised substring of the source file."""
    q, src = rec.get(qcol, ""), rec.get(scol, "")
    if not q: return ""
    p = ROOT / src.split(";")[0].split(" (")[0].strip()
    if not p.is_file(): return "NO_SOURCE"
    text = norm(p.read_text(errors="ignore"))
    return "OK" if all(norm(x) in text for x in q.split(SEP)) else "FAIL"

def cohen_kappa(a, b):
    n = len(a); po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[c] * cb[c] for c in set(a) | set(b)) / n ** 2
    return (po - pe) / (1 - pe) if pe < 1 else 1.0

def main():
    logging.basicConfig(filename=ROOT / "logs/recount_v2_build.log", level=logging.INFO, format="%(asctime)s %(message)s")
    rows = list(csv.DictReader(V1.open(), delimiter="\t"))
    tier = {r["citekey"]: r["tier"] for r in csv.DictReader(SEL.open(), delimiter="\t")}
    assert Counter(tier[r["citekey"]] for r in rows) == Counter({"2": 9, "1": 6}), "old 6+9 not reproduced"
    out = []
    for r in rows:
        k = r["citekey"]; o = O.get(k, {})
        n = dict(r)
        n["v1_new_verdict"] = r["new_verdict"]
        n["old_stratum"] = "multi-omics (reader tier 1)" if tier[k] == "1" else "single-omics (reader tier 2, RNA-only)"
        n["v1_stratum"] = r["stratum"]
        n["new_verdict"] = {"not assessable": "no_linear_comparator", "context only (target in input; FA vs totalVI qualitative, no numbers)": "context_only"}.get(r["new_verdict"], r["new_verdict"])
        n.update(o)
        n["preprint_status"] = PREPRINT.get(k, "")
        n["design_group"] = design_group(k, tier[k], n.get("new_stratum", ""))
        for c in ("seurat_step", "tuning_note", "new_stratum", "stratum_basis"): n.setdefault(c, o.get(c, ""))
        s = json.loads((SR / f"{k}.json").read_text())
        n["sr_category"] = SR2LABEL[s["category"]]; n["sr_stratum_at_test"] = s["stratum_at_test"]
        n["sr_agree"] = "y" if n["sr_category"] == n["new_verdict"] else "n"
        n["changed_vs_v1"] = "y" if n["new_verdict"] != r["new_verdict"] else "n"
        n["evidence_quote_check"] = quote_check(n, "evidence_quote", "evidence_quote_source")
        n["linear_quote_check"] = quote_check(n, "linear_quote", "linear_quote_source")
        n["provisional"] = "y (second reader = single LLM; see RECOUNT_V2_NOTES)"
        out.append(n)
    cols = list(out[0]); cols = [c for c in cols if c != "stratum"] ; 
    with V2.open("w", newline="") as f:
        w = csv.DictWriter(f, cols, delimiter="\t", extrasaction="ignore"); w.writeheader(); w.writerows(out)
    bad = [(n["citekey"], c) for n in out for c in ("evidence_quote_check", "linear_quote_check") if n[c] in ("FAIL", "NO_SOURCE")]
    logging.info("wrote %d rows; quote failures: %s", len(out), bad)
    print("rows", len(out), "quote failures", bad)
    a = [n["new_verdict"] for n in out]; b = [n["sr_category"] for n in out]
    print("kappa", round(cohen_kappa(a, b), 3), "agree", sum(x == y for x, y in zip(a, b)), "/", len(a))
    print("disagree", [(n["citekey"], n["new_verdict"], n["sr_category"]) for n in out if n["sr_agree"] == "n"])
    print(Counter(a))

if __name__ == "__main__":
    main()
