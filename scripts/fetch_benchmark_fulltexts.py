#!/usr/bin/env python3
"""
Lawful open-access full-text fetcher for benchmark candidates.
Given --cids BM-0089,BM-0240,... (or --all-non-excluded):
  1. Checks if handoff/inventory/text/<pmid>.txt already exists locally -> symlinks/copies to handoff/benchmarks/text/<cid>.txt
  2. Tries Europe PMC OA fullTextXML (PMC / PPR) -> strips XML tags to clean plain text
  3. Tries arXiv PDF / bioRxiv PDF / PMLR PDF / OpenAlex OA PDF URL -> saves handoff/benchmarks/pdf/<cid>.pdf
Never bypasses paywalls or CAPTCHAs; logs access status to handoff/benchmarks/fetch_log.json.
"""
import os
import argparse
import json
import re
import shutil
import time
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

DEDUP_PATH = Path("handoff/benchmarks/dedup_candidates.jsonl")
SCREEN_PATH = Path("handoff/benchmarks/screen_results.json")
TXT_DIR = Path("handoff/benchmarks/text")
PDF_DIR = Path("handoff/benchmarks/pdf")
LOG_PATH = Path("handoff/benchmarks/fetch_log.json")
INV_TXT = Path("handoff/inventory/text")

TXT_DIR.mkdir(parents=True, exist_ok=True)
PDF_DIR.mkdir(parents=True, exist_ok=True)

HEADERS = {"User-Agent": f"LR-Multiomics-Review/1.0 (mailto:{os.environ.get('CONTACT_EMAIL', 'research@example.org')})"}


def http_get(url: str, timeout: int = 35):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        ctype = resp.headers.get("Content-Type", "")
        return resp.read(), ctype, resp.geturl()


def xml_to_text(xml_bytes: bytes) -> str:
    try:
        root = ET.fromstring(xml_bytes)
        parts = []
        for elem in root.iter():
            if elem.text and elem.text.strip():
                parts.append(elem.text.strip())
            if elem.tail and elem.tail.strip():
                parts.append(elem.tail.strip())
        return "\n".join(parts)
    except Exception:
        txt = re.sub(r"<[^>]+>", " ", xml_bytes.decode("utf-8", errors="replace"))
        return re.sub(r"\s+", " ", txt)


def lookup_pmcid(pmid: str) -> str:
    try:
        raw, _, _ = http_get(f"https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=EXT_ID:{pmid}&format=json&resultType=lite")
        data = json.loads(raw.decode("utf-8", errors="replace"))
        res = (data.get("resultList") or {}).get("result") or []
        if res and res[0].get("pmcid"):
            return res[0]["pmcid"]
    except Exception:
        pass
    return ""


def fetch_one(rec: dict) -> dict:
    cid = rec["cid"]
    pmid = (rec.get("pmid") or "").strip()
    txt_out = TXT_DIR / f"{cid}.txt"
    pdf_out = PDF_DIR / f"{cid}.pdf"

    if txt_out.exists() and txt_out.stat().st_size > 2000:
        return {"cid": cid, "status": "cached_txt", "path": str(txt_out), "bytes": txt_out.stat().st_size}
    if pdf_out.exists() and pdf_out.stat().st_size > 10000:
        return {"cid": cid, "status": "cached_pdf", "path": str(pdf_out), "bytes": pdf_out.stat().st_size}

    # 1. Local inventory text
    if pmid and (INV_TXT / f"{pmid}.txt").exists():
        shutil.copy2(INV_TXT / f"{pmid}.txt", txt_out)
        return {"cid": cid, "status": "local_inventory", "path": str(txt_out), "bytes": txt_out.stat().st_size}

    # 2. Europe PMC fullTextXML (PMC or PPR)
    epmc_ids = []
    if pmid:
        pmcid = lookup_pmcid(pmid)
        if pmcid:
            epmc_ids.append(pmcid)
    if rec.get("epmc_src") == "PPR" and rec.get("epmc_id"):
        epmc_ids.append(rec["epmc_id"])

    for eid in epmc_ids:
        try:
            raw, ctype, _ = http_get(f"https://www.ebi.ac.uk/europepmc/webservices/rest/{eid}/fullTextXML")
            if raw and len(raw) > 2000 and b"<" in raw[:200]:
                txt = xml_to_text(raw)
                if len(txt) > 1500:
                    txt_out.write_text(txt, encoding="utf-8")
                    return {"cid": cid, "status": f"epmc_xml:{eid}", "path": str(txt_out), "bytes": len(txt)}
        except Exception:
            pass

    # 3. Direct lawful OA PDF URLs (arXiv, bioRxiv, PMLR, OpenAlex oa_pdf)
    pdf_urls = []
    if rec.get("oa_pdf"):
        pdf_urls.append(rec["oa_pdf"])
    if rec.get("arxiv_id"):
        pdf_urls.append(f"https://arxiv.org/pdf/{rec['arxiv_id']}.pdf")
    doi = rec.get("doi") or ""
    if doi.startswith("10.1101/"):
        pdf_urls.append(f"https://www.biorxiv.org/content/{doi}.full.pdf")
    if "proceedings.mlr.press" in (rec.get("url") or ""):
        u = rec["url"]
        if u.endswith(".html"):
            stem = u.rsplit("/", 1)[-1].replace(".html", "")
            base = u.rsplit("/", 1)[0]
            pdf_urls.append(f"{base}/{stem}/{stem}.pdf")

    for u in pdf_urls:
        try:
            raw, ctype, final_u = http_get(u)
            if raw[:4] == b"%PDF" and len(raw) > 10000:
                pdf_out.write_bytes(raw)
                return {"cid": cid, "status": f"oa_pdf:{final_u}", "path": str(pdf_out), "bytes": len(raw)}
        except Exception:
            pass
        time.sleep(0.2)

    return {"cid": cid, "status": "unavailable_oa", "path": "", "bytes": 0}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cids", help="Comma-separated list of CIDs to fetch")
    ap.add_argument("--decisions", default="likely_tier_A", help="Comma-separated decisions to fetch if --cids not given")
    args = ap.parse_args()

    recs = {r["cid"]: r for r in (json.loads(l) for l in DEDUP_PATH.read_text().splitlines() if l.strip())}
    if args.cids:
        target_cids = [c.strip() for c in args.cids.split(",") if c.strip()]
    else:
        decs = set(d.strip() for d in args.decisions.split(","))
        scr = json.loads(SCREEN_PATH.read_text())
        target_cids = [x["cid"] for x in scr if x["decision"] in decs]

    existing_log = json.loads(LOG_PATH.read_text()) if LOG_PATH.exists() else {}
    todo = [c for c in target_cids if c in recs]
    print(f"Fetching {len(todo)} full texts (10 workers)...", flush=True)
    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = {ex.submit(fetch_one, recs[cid]): cid for cid in todo}
        done = 0
        for fut in as_completed(futs):
            cid = futs[fut]
            done += 1
            try:
                res = fut.result()
            except Exception as e:
                res = {"cid": cid, "status": f"error:{e}", "path": "", "bytes": 0}
            existing_log[cid] = res
            print(f"  [{done}/{len(todo)}] {cid}: {res['status']} ({res['bytes']} B)", flush=True)

    LOG_PATH.write_text(json.dumps(existing_log, indent=2), encoding="utf-8")
    ok = sum(1 for c in todo if existing_log.get(c, {}).get("path"))
    print(f"DONE. Obtained {ok}/{len(todo)} full texts.", flush=True)


if __name__ == "__main__":
    main()
