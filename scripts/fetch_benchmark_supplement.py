#!/usr/bin/env python3
"""
Supplemental retrieval for Tier A benchmarks:
  1. Unquoted arXiv queries (arXiv API drops quoted phrases)
  2. OpenAlex forward citations of bioRxiv Lance 2022 (10.1101/2022.04.11.487796) and scMoFormer / DANCE
  3. Backfill missing abstracts for existing dedup_candidates.jsonl records via Europe PMC
Merges into handoff/benchmarks/dedup_candidates.jsonl.
"""
import os
import json
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

DEDUP_PATH = Path("handoff/benchmarks/dedup_candidates.jsonl")
HEADERS = {"User-Agent": f"LR-Multiomics-Review/1.0 (mailto:{os.environ.get('CONTACT_EMAIL', 'research@example.org')})"}


def fetch_json(url: str, retries: int = 3):
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8", errors="replace"))
        except Exception as e:
            if attempt == retries - 1:
                print(f"[WARN] GET failed ({url[:90]}): {e}", flush=True)
                return None
            time.sleep(0.4 * (2 ** attempt))
    return None


def fetch_text(url: str, retries: int = 3):
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except Exception as e:
            if attempt == retries - 1:
                print(f"[WARN] GET text failed ({url[:90]}): {e}", flush=True)
                return None
            time.sleep(0.5 * (2 ** attempt))
    return None


def norm_t(t): return re.sub(r"[^a-z0-9]+", "", (t or "").lower())
def norm_doi(d): return re.sub(r"^https?://(dx\.)?doi\.org/", "", (d or "").strip().lower())


def reconstruct_oa_abs(inv):
    if not inv or not isinstance(inv, dict):
        return ""
    pairs = sorted((pos, w) for w, ps in inv.items() for pos in ps)
    return " ".join(w for _, w in pairs)


def arxiv_search(query: str, tag: str, bench: str, max_results: int = 50):
    hits = []
    url = f"http://export.arxiv.org/api/query?search_query={urllib.parse.quote(query)}&start=0&max_results={max_results}"
    xml_text = fetch_text(url)
    if not xml_text:
        return hits
    ns = {"a": "http://www.w3.org/2005/Atom"}
    try:
        root = ET.fromstring(xml_text)
    except Exception:
        return hits
    for entry in root.findall("a:entry", ns):
        id_url = (entry.findtext("a:id", "", ns) or "").strip()
        m = re.search(r"arxiv\.org/abs/([0-9]{4}\.[0-9]{4,5}(?:v\d+)?)", id_url)
        arxiv_id = re.sub(r"v\d+$", "", m.group(1)) if m else ""
        title = re.sub(r"\s+", " ", (entry.findtext("a:title", "", ns) or "").strip())
        summary = re.sub(r"\s+", " ", (entry.findtext("a:summary", "", ns) or "").strip())
        published = (entry.findtext("a:published", "", ns) or "")[:4]
        authors = ", ".join((a.findtext("a:name", "", ns) or "").strip() for a in entry.findall("a:author", ns)[:6])
        hits.append({
            "source_api": "arxiv", "query_tag": tag, "benchmark_hint": bench,
            "pmid": "", "doi": "", "arxiv_id": arxiv_id, "epmc_id": "", "epmc_src": "", "openalex_id": "",
            "title": title, "year": published, "journal": "arXiv", "authors": authors,
            "abstract": summary, "pub_type": "preprint", "url": id_url,
            "oa_pdf": f"https://arxiv.org/pdf/{arxiv_id}.pdf" if arxiv_id else "",
        })
    print(f"[arxiv] {tag}: {len(hits)}", flush=True)
    return hits


def oa_citations_by_doi(doi: str, tag: str, bench: str):
    w = fetch_json(f"https://api.openalex.org/works/https://doi.org/{doi}")
    if not w or not w.get("id"):
        print(f"[oa] DOI not found: {doi}", flush=True)
        return []
    short_id = w["id"].split("/")[-1]
    print(f"[oa] {tag} anchor {short_id} cited_by={w.get('cited_by_count')}", flush=True)
    hits = []
    cursor = "*"
    for _ in range(5):
        url = f"https://api.openalex.org/works?filter=cites:{short_id}&per-page=200&cursor={urllib.parse.quote(cursor)}"
        data = fetch_json(url)
        if not data:
            break
        res = data.get("results") or []
        if not res:
            break
        for r in res:
            ids = r.get("ids") or {}
            pmid = (ids.get("pmid") or "").replace("https://pubmed.ncbi.nlm.nih.gov/", "")
            loc = r.get("primary_location") or {}
            venue = (loc.get("source") or {}).get("display_name") or ""
            is_pre = (r.get("type") == "preprint") or any(k in venue.lower() for k in ["biorxiv", "arxiv", "medrxiv", "research square", "preprint"])
            authors = ", ".join((a.get("author") or {}).get("display_name", "") for a in (r.get("authorships") or [])[:6])
            hits.append({
                "source_api": "openalex", "query_tag": tag, "benchmark_hint": bench,
                "pmid": pmid, "doi": norm_doi(r.get("doi") or ""), "arxiv_id": "", "epmc_id": "", "epmc_src": "",
                "openalex_id": r.get("id") or "", "title": r.get("title") or "", "year": str(r.get("publication_year") or ""),
                "journal": venue, "authors": authors, "abstract": reconstruct_oa_abs(r.get("abstract_inverted_index")),
                "pub_type": "preprint" if is_pre else "article",
                "url": loc.get("landing_page_url") or (r.get("doi") or ""),
                "oa_pdf": (r.get("open_access") or {}).get("oa_url") or "",
            })
        nxt = (data.get("meta") or {}).get("next_cursor")
        if not nxt or len(res) < 200:
            break
        cursor = nxt
        time.sleep(0.15)
    print(f"[oa] {tag}: {len(hits)}", flush=True)
    return hits


def main():
    recs = [json.loads(l) for l in DEDUP_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
    idx_doi = {r["doi"]: i for i, r in enumerate(recs) if r.get("doi")}
    idx_pmid = {r["pmid"]: i for i, r in enumerate(recs) if r.get("pmid")}
    idx_arxiv = {r["arxiv_id"]: i for i, r in enumerate(recs) if r.get("arxiv_id")}
    idx_title = {norm_t(r["title"]): i for i, r in enumerate(recs) if r.get("title")}

    new_hits = []
    # 1. Unquoted arXiv searches
    for q, tag, bench in [
        ("all:GEX2ADT", "arxiv_B2_gex2adt_uq", "B2"),
        ("all:CITE-seq AND all:NeurIPS", "arxiv_B2_citeseq_neurips_uq", "B2"),
        ("all:CITE-seq AND all:Kaggle", "arxiv_B3_citeseq_kaggle_uq", "B3"),
        ("all:CITE-seq AND all:BMMC", "arxiv_B2_citeseq_bmmc_uq", "B2"),
        ("all:CPTAC AND all:DREAM", "arxiv_B1_cptac_dream_uq", "B1"),
        ("all:scMoFormer OR (all:DANCE AND all:GEX2ADT)", "arxiv_B2_dance_scmoformer", "B2"),
    ]:
        new_hits.extend(arxiv_search(q, tag, bench, 50))
        time.sleep(1.0)

    # 2. BioRxiv Lance 2022 citations + DANCE paper citations + scMoFormer citations
    new_hits.extend(oa_citations_by_doi("10.1101/2022.04.11.487796", "oa_cit_B2_Lance2022_biorxiv", "B2"))
    new_hits.extend(oa_citations_by_doi("10.1101/2022.10.19.512741", "oa_cit_B2_DANCE_biorxiv", "B2"))

    added = 0
    for h in new_hits:
        doi, pmid, ax, nt = h["doi"], h["pmid"], h["arxiv_id"], norm_t(h["title"])
        if not nt and not doi and not pmid:
            continue
        ex = idx_doi.get(doi) if doi else None
        if ex is None and pmid: ex = idx_pmid.get(pmid)
        if ex is None and ax: ex = idx_arxiv.get(ax)
        if ex is None and nt: ex = idx_title.get(nt)
        if ex is not None:
            r = recs[ex]
            if h["query_tag"] not in r["query_tags"]: r["query_tags"].append(h["query_tag"])
            if h["benchmark_hint"] not in r["benchmark_hints"]: r["benchmark_hints"].append(h["benchmark_hint"])
            if h["source_api"] not in r["source_apis"]: r["source_apis"].append(h["source_api"])
            if len(h.get("abstract") or "") > len(r.get("abstract") or ""): r["abstract"] = h["abstract"]
            for k in ["pmid", "doi", "arxiv_id", "oa_pdf", "url"]:
                if not r.get(k) and h.get(k): r[k] = h[k]
        else:
            i = len(recs)
            r = {
                "cid": f"BM-{i+1:04d}",
                "pmid": pmid, "doi": doi, "arxiv_id": ax, "epmc_id": "", "epmc_src": "",
                "openalex_id": h.get("openalex_id", ""), "title": h["title"], "year": h["year"],
                "journal": h["journal"], "authors": h["authors"], "abstract": h["abstract"],
                "pub_type": h["pub_type"], "url": h["url"], "oa_pdf": h.get("oa_pdf", ""),
                "query_tags": [h["query_tag"]], "benchmark_hints": [h["benchmark_hint"]],
                "source_apis": [h["source_api"]],
            }
            recs.append(r)
            added += 1
            if doi: idx_doi[doi] = i
            if pmid: idx_pmid[pmid] = i
            if ax: idx_arxiv[ax] = i
            if nt: idx_title[nt] = i

    # 3. Backfill missing abstracts for records with PMID via Europe PMC
    missing_pmids = [r for r in recs if r.get("pmid") and len(r.get("abstract") or "") < 30]
    print(f"[backfill] {len(missing_pmids)} records with PMID missing abstract", flush=True)
    filled = 0
    for i in range(0, len(missing_pmids), 25):
        batch = missing_pmids[i:i+25]
        q = " OR ".join(f"EXT_ID:{r['pmid']}" for r in batch)
        data = fetch_json(f"https://www.ebi.ac.uk/europepmc/webservices/rest/search?query={urllib.parse.quote(q)}&format=json&resultType=core&pageSize=25")
        if not data:
            continue
        by_pm = {str(x.get("pmid") or ""): x for x in ((data.get("resultList") or {}).get("result") or [])}
        for r in batch:
            x = by_pm.get(r["pmid"])
            if x and x.get("abstractText"):
                r["abstract"] = x["abstractText"]
                filled += 1
        time.sleep(0.15)

    with DEDUP_PATH.open("w", encoding="utf-8") as f:
        for r in recs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"DONE. Added {added} new unique records (total {len(recs)}), backfilled {filled} abstracts.", flush=True)


if __name__ == "__main__":
    main()
