"""Extraction of manually/OA-obtained PDFs with an LLM API using the SAME prompt/verify as bridge_fullrun_extract.py (DEV-11: DeepSeek pro replaced by secondary LLM wrapper).
Usage: python3 -I scripts/bridge_pdf_extract.py [--limit N] [--workers 8] [--model default]. Output handoff/bridge/full_extract_pdf/b<branch>/<pmid>.json (+ .txt). Resumable."""
import argparse, csv, glob, json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bridge_fullrun_extract as E
from pypdf import PdfReader
from concurrent.futures import ThreadPoolExecutor
CD = os.environ.get("EXTRACT_API_CMD", "screening_api.py")
ap = argparse.ArgumentParser(); ap.add_argument("--limit", type=int, default=0); ap.add_argument("--workers", type=int, default=8); ap.add_argument("--model", default=os.environ.get("EXTRACT_MODEL", "default")); ap.add_argument("--only", default=""); a = ap.parse_args()
br = {r["pmid"]: r["branch"].lstrip("b") for r in csv.DictReader(open("handoff/bridge/pdf250/list.tsv"), delimiter="\t")}
def work(pdf):
    pm = os.path.basename(pdf)[:-4]; b = br.get(pm); istxt = pdf.endswith(".txt")
    if not b: return pm, "nobranch"
    d = f"handoff/bridge/full_extract_pdf/b{b}"; os.makedirs(d, exist_ok=True); jp = f"{d}/{pm}.json"
    if os.path.exists(jp) and json.load(open(jp)).get("status") == "READ": return pm, "cached"
    try: t = re.sub(r"\s+", " ", open(pdf, errors="ignore").read() if istxt else " ".join((p.extract_text() or "") for p in PdfReader(pdf).pages))
    except Exception as e: return pm, "pdf_err"
    if len(t) < 3000: json.dump({"pmid": pm, "branch": b, "status": "NO_TEXT"}, open(jp, "w")); return pm, "no_text"
    tp = f"{d}/{pm}.txt"; open(tp, "w").write(t[:E.MAXCHARS])
    out = ""
    for i in range(2):
        r = subprocess.run(["python3", CD, E.prompt(b), "-c", tp, "--model", a.model, "--max-tokens", "32000"], capture_output=True, text=True)
        out = r.stdout; body = re.split(r"\[(?:usage|llm_usage|deepseek_usage)\]", out)[0]; m = re.search(r"\{.*\}", body, re.S)
        try: dd = json.loads(m.group(0)) if m else None
        except Exception: dd = None
        if dd and isinstance(dd.get("fields"), dict) and dd["fields"]: break
    us = re.search(r"\[(?:usage|llm_usage|deepseek_usage)\] (\{.*\})", out); us = json.loads(us.group(1)) if us else {}
    valid = bool(dd and isinstance(dd.get("fields"), dict) and dd["fields"])
    ver = E.verify(dd, E.NRM(t[:E.MAXCHARS])) if valid else {}
    json.dump({"sid": pm, "branch": b, "pmid": pm, "fulltext_source": "PAGE_TEXT" if istxt else "PDF", "text_truncated": len(t) > E.MAXCHARS, "status": "READ" if valid else "INVALID", "valid": valid,
               "extraction": dd if valid else None, "quotes_verified": ver, "usage": us, "raw": None if valid else out[:800]}, open(jp, "w"), indent=1)
    return pm, f"{'READ' if valid else 'INVALID'} q {sum(ver.values())}/{len(ver)} ${us.get('usd')}"
pdfs = sorted(glob.glob("paperPDFs/pdf250/*.pdf")); have = {os.path.basename(x)[:-4] for x in pdfs}; pdfs += [x for x in sorted(glob.glob("paperPDFs/pdf250/*.txt")) if os.path.basename(x)[:-4] not in have]
if a.only: pdfs = [x for x in pdfs if x.endswith(a.only)]
if a.limit: pdfs = pdfs[:a.limit]
with ThreadPoolExecutor(a.workers) as ex:
    for pm, st in ex.map(work, pdfs): print(pm, st, flush=True)
