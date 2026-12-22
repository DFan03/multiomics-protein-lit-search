"""Deep read of key papers (a1 RNA->protein B1; B2 model-comparison). Fetch open full text, DeepSeek pro digest with verbatim quotes.
Usage: python3 -I scripts/bridge_deepread.py [--workers 32]   Resumable (skips existing digests)."""
import csv, json, os, subprocess, sys, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from concurrent.futures import ThreadPoolExecutor
from bridge_fullrun_extract import fetch_fulltext
S = "handoff/bridge/full_synth/"; D = "handoff/bridge/deepread/"
DS = os.environ.get("DEEPSEEK_DELEGATE", "deepseek_delegate.py")
Q1 = """You are reading ONE full paper for a literature review on whether non-linear models beat linear models when predicting protein-level data from other omics layers. Write a digest in markdown with exactly these headings, each answered ONLY from the text, with a short VERBATIM quote (in quotes) for every factual claim; write 'not stated' if absent; do not guess.
## Task (input omics layers -> predicted target; is the target protein-level?)
## Data (cohort/cell type, n samples/cells, n features)
## Linear models compared (names, how tuned)
## Non-linear models compared (names, how tuned)
## Validation (split unit, held-out/external test, leakage controls, feature selection inside folds?)
## Metric and numbers (per model, with SD/CI/intervals if reported; say if none)
## Who wins and by how much (state if the difference is outside reported uncertainty; do NOT use p-value counting)
## Author caveats and your own concerns about bias (self-benchmark, untuned baseline, tiny n)
## One-line verdict for the review (does this paper support, contradict, or not inform a non-linear advantage for protein prediction?)"""
Q2 = """You are reading ONE full paper for a literature review on dry-wet (model-guided experiment) loops. Write a digest in markdown with exactly these headings, each answered ONLY from the text, with a short VERBATIM quote for every factual claim; 'not stated' if absent; do not guess.
## Loop design (what is optimised, readout, rounds, batch size, initial design)
## Models compared (the linear and non-linear surrogate/predictor models, how each was used in the loop)
## Controls (random/baseline selection arm? real wet-lab vs simulation?)
## Results with numbers (per model/arm, per round, with uncertainty if reported)
## Which model class did better, and is it within reported uncertainty?
## Caveats and your own concerns about bias
## One-line verdict for the review (does the comparison show non-linear > linear surrogate in a loop?)"""
def work(a):
    b, pm = a
    dg = f"{D}digest/b{b}_{pm}.md"
    if os.path.exists(dg): return pm, "skip"
    tp = f"{D}text/b{b}_{pm}.txt"
    if not os.path.exists(tp):
        t, pmc, src = fetch_fulltext(pm)
        if not t: open(dg, "w").write("NO_FULLTEXT\n"); return pm, "nofull"
        open(tp, "w").write(t)
    for i in range(3):
        r = subprocess.run(["python3", DS, Q1 if b == 1 else Q2, "-c", tp, "--model", "pro", "--temperature", "0", "--max-tokens", "32000", "--timeout", "900"], capture_output=True, text=True)
        if r.returncode == 0 and "[deepseek_usage]" in r.stdout and len(r.stdout) > 800:
            open(dg, "w").write(r.stdout); return pm, "ok"
    return pm, "FAIL"
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=32); w = ap.parse_args().workers
    a1 = [r["pmid"] for r in csv.DictReader(open(S + "rows_b1.tsv"), delimiter="\t") if r["family"] == "a1"]
    c2 = [r["pmid"] for r in csv.DictReader(open(S + "rows_b2.tsv"), delimiter="\t") if r["model_type_comparison"] == "y"]
    jobs = [(1, p) for p in a1] + [(2, p) for p in c2]
    with ThreadPoolExecutor(w) as ex:
        for pm, st in ex.map(work, jobs): print(pm, st, flush=True)
