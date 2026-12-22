#!/usr/bin/env python3
"""Independent second reader for the recount (DeepSeek pro). Sees ONLY the paper text + generic
rubric, never the first-pass verdict. Output: handoff/recount/second_reader/<key>.json.
Determinism: temperature 0 (delegate default); the API exposes no seed. No random code here."""
import os
import argparse, json, logging, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "handoff/recount/second_reader"
LOG = ROOT / "logs/recount_v2_second_reader.log"
DELEGATE = Path(os.environ.get("DEEPSEEK_DELEGATE", "deepseek_delegate.py"))
PAPERS = {  # key -> full-text file (ids from handoff/recount/recount.tsv text_source column)
    "wang2026dgat": "42168176", "hu2024benchmarking": "39322753", "wang2026t2pdecoder": "42277023",
    "zhao2026sequence": "41975483", "pmid36459654": "36459654", "xu2022evaluation": "35352096",
    "pmid32710834": "32710834", "pmid37434182": "37434182", "lakkis2023multiuse": "36873621",
    "gayoso2021totalvi": "33589839", "minoura2021scmm": "35474667", "pmid34179082": "34179082",
    "zhou2020surface": "32005835", "fu2025benchmarking": "40640531", "pmid37798250": "37798250"}
CATS = ["win_nonlinear", "mixed", "tie", "linear_better", "no_linear_comparator",
        "pending_verification", "ineligible_review", "context_only"]
SYSTEM = "You are a careful methods reader. Answer with one JSON object only, no prose, no code fence."
TASK = f"""Read the paper text in the context file. Question: does this paper compare LINEAR and NON-LINEAR models for predicting protein-level measurements from other omics layers, and who wins?
Definitions. Linear = prediction affine in features or a linear latent; fitted by (penalised) least squares, PLS, CCA, or a linear factor model with linear decoder (OLS, ridge, lasso, elastic net, PLS, CCA, MOFA+). Non-linear = any estimator outside that (NN/MLP, trees/boosting, kernel SVR, VAE with non-linear decoder). Non-parametric transfer pipelines (Seurat anchors/WNN, LIGER) are NEITHER and are never labelled linear. Classify by estimator family, not software name.
Return JSON with keys:
 linear_comparator_present: "yes"|"no"|"unclear"
 linear_method: string (estimator actually used, or "none")
 linear_quote: verbatim substring of the text showing the linear estimator ("" if none)
 input_layers_at_test: list of omics layers available as input when predicting held-out data
 target_in_input_at_test: "yes"|"no"|"unclear" (is the target protein itself an input at test)
 stratum_at_test: "single_omics"|"multi_omics"|"unclear" (multi = at least 2 measured input layers at test)
 result_quote: verbatim substring giving the direct linear vs non-linear RESULT ("" if none)
 seurat_step: if Seurat is the only classical baseline, which step (anchor transfer / WNN / ridge or regression / not stated); else ""
 is_review: true|false
 category: one of {CATS}
   (win_nonlinear / mixed / tie / linear_better = verdict where a genuine linear comparator exists; no_linear_comparator = none of the compared methods is linear; pending_verification = linear status of a comparator or panel membership cannot be established from the text; ineligible_review = review or out of scope; context_only = target protein is an input at test, so task is imputation/denoising)
 rationale: <=40 words
Quotes must be copied exactly from the text."""

def run_one(key, ftid, max_tokens):
    out = OUT / f"{key}.json"
    if out.exists():
        return key, "cached"
    src = ROOT / f"search/ft/{ftid}.txt"
    t0 = time.time()
    p = subprocess.run([sys.executable, str(DELEGATE), TASK, "-c", str(src), "--model", "pro",
                        "--system", SYSTEM, "--max-tokens", str(max_tokens), "--timeout", "900"],
                       capture_output=True, text=True)
    raw = p.stdout
    (OUT / f"{key}.raw.txt").write_text(raw + p.stderr)
    usage = re.search(r"\[deepseek_usage\] (\{.*\})", raw)
    body = raw.split("[deepseek_usage]")[0].strip()
    body = re.sub(r"^```(?:json)?|```$", "", body.strip(), flags=re.M).strip()
    try:
        d = json.loads(body)
    except json.JSONDecodeError as e:
        logging.error("%s: bad JSON (%s); usage=%s", key, e, usage and usage.group(1))
        return key, "FAIL"
    d["_usage"] = json.loads(usage.group(1)) if usage else None
    out.write_text(json.dumps(d, indent=1, ensure_ascii=False))
    logging.info("%s ok %.0fs usage=%s", key, time.time() - t0, d["_usage"])
    return key, "ok"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keys", nargs="*", default=list(PAPERS))
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--max-tokens", type=int, default=32000)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True); LOG.parent.mkdir(exist_ok=True)
    logging.basicConfig(filename=LOG, level=logging.INFO, format="%(asctime)s %(message)s")
    logging.info("start keys=%s", a.keys)
    with ThreadPoolExecutor(a.workers) as ex:
        res = list(ex.map(lambda k: run_one(k, PAPERS[k], a.max_tokens), a.keys))
    print(res); logging.info("done %s", res)

if __name__ == "__main__":
    main()
