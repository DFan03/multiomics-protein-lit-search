#!/usr/bin/env python3
"""
Parallel, resumable DeepSeek V4.1 Flash (`deepseek-flash`) full-text extractor
for Tier A / Tier B shared-benchmark papers (B1 DREAM CPTAC, B2 NeurIPS 2021
GEX2ADT, B3 Kaggle 2022 CITE-seq).

- Reads DEEPSEEK_API_KEY strictly from the DEEPSEEK_API_KEY environment variable.
- Converts any .pdf in handoff/benchmarks/pdf/ to cached .txt in
  handoff/benchmarks/text/ using pypdf, enabling both
  DeepSeek reading AND 100% alnum-normalised verbatim quote verification.
- Saves per-paper JSON to handoff/benchmarks/out/<cid>.json (skips existing
  unless --overwrite).
- Logs progress and token usage to logs/deepseek_extract_benchmarks.log.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

API_URL = "https://api.deepseek.com/v1/chat/completions"
DEDUP_PATH = Path("handoff/benchmarks/dedup_candidates.jsonl")
FETCH_LOG = Path("handoff/benchmarks/fetch_log.json")
TXT_DIR = Path("handoff/benchmarks/text")
PDF_DIR = Path("handoff/benchmarks/pdf")
OUT_DIR = Path("handoff/benchmarks/out")
LOG_PATH = Path("logs/deepseek_extract_benchmarks.log")

OUT_DIR.mkdir(parents=True, exist_ok=True)
TXT_DIR.mkdir(parents=True, exist_ok=True)
LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

MAX_CHARS = 140_000  # Strip references tail and cap safely


def strip_references_tail(text: str) -> str:
    # Trim trailing bibliography to save tokens and keep reasoning focused on methods/results
    m = re.search(r"\n\s*(?:REFERENCES|References|Bibliography)\s*\n", text[len(text) // 2:])
    if m:
        cut = len(text) // 2 + m.start()
        if cut > 5000:
            return text[:cut]
    return text


def load_api_key() -> str:
    return os.environ.get("DEEPSEEK_API_KEY", "").strip()


def alnum(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower())


def pdf_to_txt(pdf_path: Path, txt_path: Path) -> bool:
    if txt_path.exists() and txt_path.stat().st_size > 1500:
        return True
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(pdf_path))
        text = "\n".join((page.extract_text() or "") for page in reader.pages)
        txt_path.write_text(text, encoding="utf-8")
        return txt_path.exists() and txt_path.stat().st_size > 1500
    except Exception:
        return False


SYSTEM_PROMPT = """You are a strict biomedical machine-learning reviewer extracting structured benchmark evidence from full-text scientific papers.
Rules:
1. Extract ONLY what is explicitly stated in the provided paper text. Never invent numbers; write "not stated" when absent.
2. Benchmark definitions:
   - B1: NCI-CPTAC DREAM Proteogenomics Challenge (Yang et al. 2020) — Sub-challenge 2 (protein from RNA+CNA on blinded 108 breast / 62+20 ovarian confirmatory cohorts; mean per-protein Pearson r / NRMSE) or Sub-challenge 3 (phosphoprotein).
   - B2: NeurIPS 2021 Multimodal Single-Cell Data Integration, "predict modality" GEX2ADT task (BMMC CITE-seq; official competition test split; RMSE).
   - B3: Kaggle 2022 / NeurIPS 2022 "Open Problems - Multimodal Single-Cell Integration" CITE-seq task (CD34+ HSPC, held-out days/donors; cell-wise Pearson correlation).
3. Comparability tier:
   - "A": evaluates >=1 protein/ADT/phosphoprotein prediction model on the OFFICIAL held-out test set / official leaderboard of B1, B2, or B3 with a comparable metric.
   - "B": uses the same dataset (CPTAC breast/ovarian, NeurIPS 2021 BMMC, or Kaggle 2022 CD34+ HSPC) for protein/ADT prediction, but with the authors' OWN split or a different metric.
   - "C": predicts protein/ADT on other datasets only.
   - "exclude": does NOT predict protein/ADT/phosphoprotein levels.
4. Frozen model classes:
   - "mRNA_proxy": cognate transcript used directly as prediction (NOT linear).
   - "linear_parametric": OLS/MLR, ridge, LASSO, elastic net, PLS, CCA, MOFA+.
   - "nonlinear_parametric": RF, LightGBM/XGBoost/CatBoost/GBDT, RBF-SVM, RBF Kernel Ridge Regression (RBF-KRR), MARS, NN/MLP/CNN/VAE/GNN/Transformer/Diffusion.
   - "neighbour_based": Seurat anchor transfer / WNN / kNN (NOT linear).
   - "hybrid_or_ensemble": combines linear/proxy with non-linear (name components).
5. Every non-trivial number or claim MUST include an EXACT verbatim substring quote (<=25 words, copied verbatim from the text without paraphrasing) and its section/table/page location.
6. Return valid JSON ONLY."""


def build_user_prompt(rec: dict, text: str) -> str:
    return f"""Paper metadata:
- CID: {rec['cid']} | PMID: {rec.get('pmid','')} | DOI: {rec.get('doi','')} | Year: {rec.get('year','')} | Type: {rec.get('pub_type','')}
- Title: {rec.get('title','')}

Return a single JSON object with these exact keys:
{{
  "cid": "{rec['cid']}",
  "pmid": "{rec.get('pmid','')}",
  "doi": "{rec.get('doi','')}",
  "title": "{rec.get('title','')}",
  "pub_type": "{rec.get('pub_type','')}",
  "benchmark": "B1" | "B2" | "B3" | "multiple" | "none",
  "is_relevant": "yes/no/partly + 1-line reason",
  "data_type": "bulk" | "single_cell" | "both" | "none",
  "datasets": [{{"name": "", "version_accession": "", "n_samples_or_cells": "", "public": "yes/no"}}],
  "input_layers": "",
  "target": "",
  "methods_linear": [],
  "methods_nonlinear": [],
  "baselines_in_paper": "",
  "baseline_tuning": "",
  "split": "",
  "metric": "",
  "uncertainty": "",
  "key_result": "",
  "direction": "nonlinear_better" | "linear_better" | "within_uncertainty" | "not_reported" | "no_comparison",
  "same_benchmark_as": "",
  "comparability_tier": "A" | "B" | "C" | "exclude",
  "tier_reason": "",
  "has_linear_vs_nonlinear_tierA": true/false,
  "leaderboard_rows": [
    {{
      "benchmark": "B1|B2|B3",
      "method_name": "",
      "model_class": "linear_parametric|nonlinear_parametric|mRNA_proxy|neighbour_based|hybrid_or_ensemble|unclear",
      "split_subset": "",
      "metric": "",
      "score": "",
      "uncertainty": "",
      "tuning": "",
      "verbatim_quote": "EXACT substring <=25 words from text",
      "location": "Table/Section/Page"
    }}
  ],
  "concerns": [],
  "quotes": [
    {{"field": "", "quote": "EXACT substring <=25 words from text", "location": ""}}
  ]
}}

=== FULL TEXT START ===
{text[:MAX_CHARS]}
=== FULL TEXT END ==="""


def call_deepseek(api_key: str, user_prompt: str, model: str = "deepseek-flash", retries: int = 4):
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.0,
        "max_tokens": 32768,
        "response_format": {"type": "json_object"},
    }
    data_bytes = json.dumps(payload).encode("utf-8")
    for attempt in range(retries):
        try:
            req = urllib.request.Request(
                API_URL,
                data=data_bytes,
                headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=240) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
            choice = (data.get("choices") or [{}])[0]
            content = (choice.get("message") or {}).get("content") or ""
            fin = choice.get("finish_reason")
            if not content.strip():
                if attempt < retries - 1:
                    time.sleep(2)
                    continue
                raise RuntimeError(f"Empty content (finish_reason={fin}, usage={data.get('usage')})")
            return data
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")[:300]
            if e.code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                time.sleep(2 ** (attempt + 1))
                continue
            raise RuntimeError(f"HTTP {e.code}: {body}")
        except Exception as e:
            if attempt < retries - 1:
                time.sleep(2 ** (attempt + 1))
                continue
            raise


def verify_quotes(extracted: dict, raw_text: str) -> tuple:
    norm_src = alnum(raw_text)
    quotes = []
    for q in extracted.get("quotes") or []:
        if q.get("quote"):
            quotes.append(q["quote"])
    for r in extracted.get("leaderboard_rows") or []:
        if r.get("verbatim_quote"):
            quotes.append(r["verbatim_quote"])
    ok = sum(1 for q in quotes if len(alnum(q)) >= 8 and alnum(q) in norm_src)
    return ok, len(quotes)


def process_one(cid: str, rec: dict, flog_entry: dict, api_key: str, model: str, overwrite: bool):
    out_file = OUT_DIR / f"{cid}.json"
    if out_file.exists() and not overwrite:
        return cid, "cached", {}

    txt_path = TXT_DIR / f"{cid}.txt"
    pdf_path = PDF_DIR / f"{cid}.pdf"
    if not txt_path.exists():
        if pdf_path.exists():
            if not pdf_to_txt(pdf_path, txt_path):
                return cid, "pdf_extract_failed", {}
        elif flog_entry.get("path") and Path(flog_entry["path"]).exists():
            p = Path(flog_entry["path"])
            if p.suffix == ".pdf":
                if not pdf_to_txt(p, txt_path):
                    return cid, "pdf_extract_failed", {}
            else:
                txt_path = p
        else:
            return cid, "no_fulltext", {}

    raw_text = strip_references_tail(txt_path.read_text(encoding="utf-8", errors="replace"))
    if len(raw_text) < 1000:
        return cid, "too_short", {}

    parsed = None
    last_err = None
    usage = {}
    resp_model = model
    for parse_try in range(2):
        resp = call_deepseek(api_key, build_user_prompt(rec, raw_text), model=model)
        content = ((resp.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
        usage = resp.get("usage") or {}
        resp_model = resp.get("model") or model
        s = content.strip()
        if s.startswith("```"):
            s = re.sub(r"^```(?:json)?\s*", "", s)
            s = re.sub(r"\s*```$", "", s)
        try:
            parsed = json.loads(s)
            break
        except Exception as e:
            last_err = f"{e} (len={len(s)}, fin={(resp.get('choices') or [{}])[0].get('finish_reason')})"
    if parsed is None:
        raise RuntimeError(f"JSON parse failed: {last_err}")
    q_ok, q_tot = verify_quotes(parsed, raw_text[:MAX_CHARS])
    parsed["_meta"] = {
        "reader_model": resp_model,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "source_file": str(txt_path),
        "text_chars": len(raw_text),
        "truncated": len(raw_text) > MAX_CHARS,
        "quotes_verified": f"{q_ok}/{q_tot}",
        "usage": usage,
    }
    out_file.write_text(json.dumps(parsed, indent=2, ensure_ascii=False), encoding="utf-8")
    summary = (
        f"bench={parsed.get('benchmark')} tier={parsed.get('comparability_tier')} "
        f"rows={len(parsed.get('leaderboard_rows') or [])} "
        f"lin_vs_nl_A={parsed.get('has_linear_vs_nonlinear_tierA')} "
        f"quotes={q_ok}/{q_tot} tok={usage.get('total_tokens', 0)}"
    )
    return cid, summary, usage


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cids", help="Comma-separated CIDs to extract")
    ap.add_argument("--all-available", action="store_true", help="Extract all CIDs with downloaded full texts")
    ap.add_argument("--model", default="deepseek-flash")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--overwrite", action="store_true")
    args = ap.parse_args()

    api_key = load_api_key()
    if not api_key:
        print("ERROR: DEEPSEEK_API_KEY not found", file=sys.stderr)
        sys.exit(1)

    recs = {r["cid"]: r for r in (json.loads(l) for l in DEDUP_PATH.read_text().splitlines() if l.strip())}
    flog = json.loads(FETCH_LOG.read_text()) if FETCH_LOG.exists() else {}

    if args.cids:
        cids = [c.strip() for c in args.cids.split(",") if c.strip()]
    elif args.all_available:
        cids = sorted(c for c, info in flog.items() if info.get("path") and Path(info["path"]).exists())
    else:
        ap.error("Specify --cids or --all-available")

    tot_prompt, tot_comp = 0, 0
    done = 0
    with LOG_PATH.open("a", encoding="utf-8") as lf:
        lf.write(f"\n=== RUN {datetime.now(timezone.utc).isoformat()} model={args.model} n={len(cids)} ===\n")
        with ThreadPoolExecutor(max_workers=args.workers) as ex:
            futs = {ex.submit(process_one, c, recs[c], flog.get(c, {}), api_key, args.model, args.overwrite): c for c in cids if c in recs}
            for fut in as_completed(futs):
                cid = futs[fut]
                done += 1
                try:
                    c, st, us = fut.result()
                    tot_prompt += us.get("prompt_tokens", 0)
                    tot_comp += us.get("completion_tokens", 0)
                    line = f"[{done}/{len(futs)}] {c}: {st}"
                except Exception as e:
                    line = f"[{done}/{len(futs)}] {cid}: ERROR {e}"
                print(line, flush=True)
                lf.write(line + "\n")
                lf.flush()
        summary_line = f"DONE {done}/{len(cids)} | total_prompt_tokens={tot_prompt} total_completion_tokens={tot_comp}"
        print(summary_line, flush=True)
        lf.write(summary_line + "\n")


if __name__ == "__main__":
    main()
