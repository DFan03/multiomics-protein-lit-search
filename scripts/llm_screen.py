"""Two-pass LLM abstract screen against the frozen two-arm protocol (handoff/select/TWO_ARM_PROTOCOL.md).

Inputs: handscreen/candidates_sheet.csv (76) and handscreen/agreement_sample_sheet.csv (150; all original X2
exclusions). ONLY the title and abstract columns are sent to the models; prefilled tag columns, the KEY file and
existing LLM tags are never read (independence).
Passes: A = DeepSeek pro (deepseek_delegate.py, temperature 0),
        B = Secondary LLM (SCREENING_API_CMD, pinned model id; the tool has no temperature option, effort=low). Different model families by design.
Outputs: logs/llm_screen_<pass>.jsonl (raw reply, parsed record, validity, usage trailer, request_id),
         logs/llm_screen.log (progress), logs/llm_screen_summary_<tag>.json, logs/llm_screen_disagreements_<tag>.tsv.
Metrics: Cohen's kappa per field (unitless, -1..1) and for decision; for the sample, false-negative rate of the
original X2 exclusion = share of sample records that a pass (and both passes) call "include", with a
rule-of-three 95% upper bound 3/n when 0 misses (exact Clopper-Pearson upper bound otherwise).
Seed: --seed (default 20261109), used only to pick the dry-run sample rows.
"""

from __future__ import annotations
import os

import argparse
import csv
import json
import logging
import random
import re
import subprocess
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
TOOLS = Path(os.environ.get("LLM_TOOLS_DIR", "tools"))
LOG = logging.getLogger("llm_screen")

YN = {"yes", "no", "unclear"}
ARMS = {"linear", "nonlinear", "both", "none"}
TIN = {"y", "n", "unclear"}
DEC = {"include", "exclude", "unclear"}
CRIT = ["c1", "c2", "c3", "c4", "arm", "target_in_input", "decision"]
ENUMS = {"c1": YN, "c2": YN, "c3": YN, "c4": YN, "arm": ARMS, "target_in_input": TIN, "decision": DEC}

PASSES = {
    "A": {"tool": "deepseek_delegate.py", "model": "pro",
          "extra": ["--temperature", "0"], "pinned": "deepseek-v4-pro"},
    "B": {"tool": os.environ.get("SCREENING_API_CMD", "screening_api.py"), "model": os.environ.get("SCREENING_MODEL_B", "secondary"),
          "extra": ["--effort", "low"], "pinned": os.environ.get("SCREENING_MODEL_B_PINNED", "secondary-ref")},
}

SYSTEM = """You screen ONE paper (title + abstract only) for a literature review. Use ONLY the text given. When the abstract does not state something, answer "unclear", never "yes" (be strict).
Question: predicting protein-level measurements from other omics layers, comparing linear and non-linear models.

Criteria (answer each yes/no/unclear):
c1 INPUT: at least TWO measured omics layers (e.g. RNA+ATAC, RNA+methylation, RNA+CNV, host-cell transcriptome+metabolome) are model inputs. RNA alone does not count.
c2 OUTPUT: the predicted target is a protein-level measurement (MS proteomics abundance, CITE-seq/antibody ADT, recombinant protein expression/titer). Proteomics only as input to predict something else = no.
c3 COMPARISON: at least one linear/classical model (PCA, CCA/PLS, MOFA/JIVE, ridge/lasso/elastic net, linear regression) AND at least one non-linear model (NN/MLP, autoencoder/VAE, trees/forests/boosting, kernel SVR, GNN, foundation model) are evaluated on the same data/split in the same study, or the paper is a review/benchmark reporting such comparisons.
c4 EVALUATION: performance on held-out data (CV, test set, external cohort) is reported.

Operational model classes: Linear = prediction affine in measured features or a linear latent (OLS, ridge, lasso, elastic net, PLS, CCA, DIABLO, MOFA+). Non-linear = anything else (NN/MLP, trees/forests/boosting, kernel SVR, VAE with non-linear decoder, GNN). Neighbour/anchor mapping pipelines (Seurat anchors/WNN, LIGER, scArches mapping) are non-parametric transfer, never linear. Classify by estimator family, not software name.
arm: which model class(es) the paper fits for the protein prediction: "linear", "nonlinear", "both", or "none" (no protein prediction model, or cannot tell).
target_in_input: "y" if the target protein is also in the model input at test time (denoising/imputation), "n" if it is not, "unclear" if not stated.
decision: "include" if the paper is eligible for an arm = c1 yes AND c2 yes AND c4 yes AND target_in_input n AND arm is linear/nonlinear/both. (c3 is recorded but is NOT required for include.) "exclude" if any of c1, c2, c4 is no, or target_in_input is y, or arm is none. Otherwise "unclear".
quote: ONE verbatim substring copied exactly from the abstract (or title) that best supports the decision. No paraphrase, no ellipsis.

Reply with ONLY one JSON object and nothing else, exactly these keys:
{"c1":"yes|no|unclear","c2":"yes|no|unclear","c3":"yes|no|unclear","c4":"yes|no|unclear","arm":"linear|nonlinear|both|none","target_in_input":"y|n|unclear","decision":"include|exclude|unclear","quote":"..."}"""


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def load_records(n_dry: int | None, seed: int) -> list[dict[str, str]]:
    """Return records (row_id, source, title, abstract). Dry run: first n/2 candidates + n/2 seeded sample rows."""
    out: dict[str, list[dict[str, str]]] = {}
    for src, name in (("candidates", "candidates_sheet.csv"), ("sample", "agreement_sample_sheet.csv")):
        with open(ROOT / "handscreen" / name, newline="") as fh:
            out[src] = [{"row_id": r["row_id"], "source": src, "title": r["title"], "abstract": r["abstract"]}
                        for r in csv.DictReader(fh)]
    if n_dry is None:
        return out["candidates"] + out["sample"]
    k = n_dry // 2
    picked = random.Random(seed).sample(out["sample"], n_dry - k)
    return out["candidates"][:k] + picked


def validate(parsed: Any, rec: dict[str, str]) -> str:
    """Return '' if valid else the reason."""
    if not isinstance(parsed, dict):
        return "not a JSON object"
    missing = [k for k in [*CRIT, "quote"] if k not in parsed]
    if missing:
        return f"missing keys {missing}"
    for k, allowed in ENUMS.items():
        if parsed[k] not in allowed:
            return f"bad value for {k}: {parsed[k]!r}"
    q = parsed["quote"]
    if not isinstance(q, str):
        return "quote not a string"
    if parsed["decision"] != "unclear" and not q.strip():
        return "empty quote"
    if q.strip() and norm(q) not in norm(rec["title"] + " " + rec["abstract"]):
        return "quote not a substring"
    return ""


def parse_reply(text: str) -> Any:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return None


def call_model(pass_id: str, rec: dict[str, str], tmpdir: Path, max_tokens: int, timeout: int) -> dict[str, Any]:
    spec = PASSES[pass_id]
    ctx = tmpdir / f"{pass_id}_{rec['row_id']}.txt"
    ctx.write_text(f"TITLE: {rec['title']}\n\nABSTRACT: {rec['abstract']}\n")
    cmd = [sys.executable, str(TOOLS / spec["tool"]), "Screen the paper in the context file. Reply with the JSON only.",
           "-c", str(ctx), "--model", spec["model"], "--system", SYSTEM, "--max-tokens", str(max_tokens), *spec["extra"]]
    result: dict[str, Any] = {"row_id": rec["row_id"], "source": rec["source"], "pass": pass_id,
                              "model": spec["pinned"], "status": "failed", "reason": "", "raw": "", "usage": None}
    t0 = time.time()
    for attempt in (1, 2):  # one retry for transient process/API errors only
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            result["reason"] = "timeout"
            continue
        if p.returncode != 0:
            result["reason"] = f"exit {p.returncode}: {p.stderr.strip()[:200]}"
            continue
        out = p.stdout.rstrip("\n").splitlines()
        usage = None
        if out and out[-1].startswith(("[usage]", "[llm_usage]", "[deepseek_usage]")):
            usage = json.loads(out[-1].split("] ", 1)[1])
            out = out[:-1]
        raw = "\n".join(out)
        result.update(raw=raw, usage=usage, attempts=attempt)
        if not raw.strip():
            result["reason"] = "empty reply"
        elif "[warning: output truncated" in raw or "[refused by safety" in raw:
            result["reason"] = "truncated or refused"
        elif usage is None:
            result["reason"] = "no usage trailer"
        else:
            parsed = parse_reply(raw)
            bad = validate(parsed, rec)
            if bad:
                result.update(status="invalid", reason=bad)
            else:
                result.update(status="ok", reason="", parsed=parsed)
        break  # parse/validation failures are not retried
    result["secs"] = round(time.time() - t0, 1)
    return result


def run_pass(pass_id: str, recs: list[dict[str, str]], tag: str, workers: int, max_tokens: int,
             timeout: int) -> dict[str, dict[str, Any]]:
    path = ROOT / "logs" / f"llm_screen_{pass_id}{tag}.jsonl"
    results: dict[str, dict[str, Any]] = {}
    t0 = time.time()
    tmpdir = ROOT / "logs" / f".llm_screen_tmp{tag}"
    tmpdir.mkdir(exist_ok=True)
    with ThreadPoolExecutor(max_workers=workers) as ex, open(path, "w") as fh:
        futs = [ex.submit(call_model, pass_id, r, tmpdir, max_tokens, timeout) for r in recs]
        for i, f in enumerate(as_completed(futs), 1):
            res = f.result()
            results[res["row_id"]] = res
            fh.write(json.dumps(res) + "\n")
            fh.flush()
            el = time.time() - t0
            LOG.info("pass %s: %d/%d (%.0f%%) elapsed %.0fs ETA %.0fs last=%s status=%s", pass_id, i, len(recs),
                     100 * i / len(recs), el, el / i * (len(recs) - i), res["row_id"], res["status"])
    for f in tmpdir.glob("*.txt"):
        f.unlink()
    tmpdir.rmdir()
    return results


def kappa(a: list[str], b: list[str]) -> float | None:
    """Cohen's kappa for two equal-length label lists; None if undefined (expected agreement = 1)."""
    n = len(a)
    if n == 0:
        return None
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in ca) / n**2
    return None if pe >= 1 else (po - pe) / (1 - pe)


def upper_bound(k: int, n: int) -> float:
    """95% one-sided upper bound on a proportion: rule of three if k = 0, else exact Clopper-Pearson."""
    if n == 0:
        return float("nan")
    if k == 0:
        return 3 / n
    from scipy.stats import beta
    return float(beta.ppf(0.95, k + 1, n - k)) if k < n else 1.0


def summarise(recs: list[dict[str, str]], resA: dict, resB: dict) -> dict[str, Any]:
    both_ok = [r["row_id"] for r in recs if resA[r["row_id"]]["status"] == "ok" and resB[r["row_id"]]["status"] == "ok"]
    P = lambda res, rid: res[rid]["parsed"]  # noqa: E731
    summary: dict[str, Any] = {
        "n_records": len(recs), "n_both_valid": len(both_ok),
        "status": {p: dict(Counter(r["status"] for r in res.values())) for p, res in (("A", resA), ("B", resB))},
        "kappa": {}, "agreement": {}}
    for c in CRIT:
        a = [P(resA, i)[c] for i in both_ok]
        b = [P(resB, i)[c] for i in both_ok]
        k = kappa(a, b)
        summary["kappa"][c] = None if k is None else round(k, 3)
        summary["agreement"][c] = round(sum(x == y for x, y in zip(a, b)) / len(a), 3) if a else None
    for src in ("candidates", "sample"):
        ids = [r["row_id"] for r in recs if r["source"] == src]
        summary[f"{src}_decisions"] = {p: dict(Counter(P(res, i)["decision"] for i in ids if res[i]["status"] == "ok"))
                                       for p, res in (("A", resA), ("B", resB))}
    sid = [r["row_id"] for r in recs if r["source"] == "sample"]
    n = len(sid)
    fn = {"A": sum(1 for i in sid if resA[i]["status"] == "ok" and P(resA, i)["decision"] == "include"),
          "B": sum(1 for i in sid if resB[i]["status"] == "ok" and P(resB, i)["decision"] == "include"),
          "either": sum(1 for i in sid if any(r[i]["status"] == "ok" and P(r, i)["decision"] == "include" for r in (resA, resB))),
          "both": sum(1 for i in sid if all(r[i]["status"] == "ok" and P(r, i)["decision"] == "include" for r in (resA, resB)))}
    n_valid = sum(1 for i in sid if i in both_ok)
    summary["false_negative_X2"] = {
        "n_sample": n, "n_sample_both_valid": n_valid, "n_include": fn,
        "rate": {k: (v / n if n else None) for k, v in fn.items()},
        "upper95": {k: upper_bound(v, n) for k, v in fn.items()},
        "note": "rule of three when 0 misses; exact Clopper-Pearson otherwise; invalid/failed records count as not-include"}
    usage: dict[str, Any] = {}
    for p, res in (("A", resA), ("B", resB)):
        us = [r["usage"] for r in res.values() if r["usage"]]
        usage[p] = {"calls": len(res), "usd_total": round(sum(u.get("usd", 0) for u in us), 4) or None,
                    "tokens_in": sum(u.get("input", u.get("prompt", 0)) for u in us),
                    "tokens_out": sum(u.get("output", u.get("completion", 0)) for u in us),
                    "mean_secs": round(sum(r["secs"] for r in res.values()) / max(len(res), 1), 1)}
    summary["usage"] = usage
    return summary


def write_disagreements(recs: list[dict[str, str]], resA: dict, resB: dict, path: Path) -> int:
    n = 0
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh, delimiter="\t")
        w.writerow(["row_id", "source", "field", "A", "B", "quote_A", "quote_B"])
        for r in recs:
            a, b = resA[r["row_id"]], resB[r["row_id"]]
            if a["status"] != "ok" or b["status"] != "ok":
                w.writerow([r["row_id"], r["source"], "INVALID", a["status"] + ":" + a["reason"],
                            b["status"] + ":" + b["reason"], "", ""])
                n += 1
                continue
            for c in CRIT:
                if a["parsed"][c] != b["parsed"][c]:
                    w.writerow([r["row_id"], r["source"], c, a["parsed"][c], b["parsed"][c],
                                a["parsed"]["quote"], b["parsed"]["quote"]])
                    n += 1
    return n


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dry-run", type=int, metavar="N", help="screen only N records (N/2 candidates + N/2 sample)")
    ap.add_argument("--full", action="store_true", help="screen all 226 records (needs explicit user approval)")
    ap.add_argument("--seed", type=int, default=20261109)
    ap.add_argument("--workers", type=int, default=4, help="parallel calls per pass")
    ap.add_argument("--max-tokens", type=int, default=32000)
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--model-a", default=None, help="override pass A DeepSeek alias (e.g. flash)")
    a = ap.parse_args(argv)
    if bool(a.dry_run) == a.full:
        ap.error("give exactly one of --dry-run N or --full")
    if a.model_a:
        PASSES["A"]["model"] = a.model_a
        PASSES["A"]["pinned"] = {"flash": "deepseek-flash", "pro": "deepseek-v4-pro"}.get(a.model_a, a.model_a)
    tag = "_dry" if a.dry_run else ""
    (ROOT / "logs").mkdir(exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s",
                        handlers=[logging.FileHandler(ROOT / "logs" / "llm_screen.log"), logging.StreamHandler()])
    recs = load_records(a.dry_run, a.seed)
    LOG.info("start %s: %d records, seed %d, workers %d, models %s / %s", tag or "full", len(recs), a.seed, a.workers,
             PASSES["A"]["pinned"], PASSES["B"]["pinned"])
    resA = run_pass("A", recs, tag, a.workers, a.max_tokens, a.timeout)
    resB = run_pass("B", recs, tag, a.workers, a.max_tokens, a.timeout)
    summary = summarise(recs, resA, resB)
    summary.update(seed=a.seed, tag=tag or "full", models={p: PASSES[p]["pinned"] for p in PASSES})
    (ROOT / "logs" / f"llm_screen_summary{tag}.json").write_text(json.dumps(summary, indent=2))
    nd = write_disagreements(recs, resA, resB, ROOT / "logs" / f"llm_screen_disagreements{tag}.tsv")
    LOG.info("done: %d disagreement rows; summary in logs/llm_screen_summary%s.json", nd, tag)
    return 0


if __name__ == "__main__":
    sys.exit(main())
