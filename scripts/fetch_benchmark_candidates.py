#!/usr/bin/env python3
"""
Exhaustive retrieval of candidate publications and preprints for the three shared
benchmarks (Tier A search):
  B1: NCI-CPTAC DREAM Proteogenomics Challenge (Yang et al. 2020, PMID 32710834)
  B2: NeurIPS 2021 Multimodal Single-Cell Data Integration, GEX2ADT (Lance et al. 2022; Luecken et al. 2021)
  B3: Kaggle 2022 / NeurIPS 2022 Open Problems - Multimodal Single-Cell Integration CITE-seq (CD34+ HSPC)

Sources:
  1. Europe PMC REST API (forward citations + full-text/abstract keyword queries incl. preprints)
  2. OpenAlex API (anchor lookup + forward citations of Yang 2020, Lance 2022, Luecken 2021, etc. + keyword queries)
  3. arXiv API (keyword queries for ML preprints)
  4. Local corpus leads already in search/candidates.jsonl and search2/candidates2.jsonl

Outputs:
  handoff/benchmarks/raw_hits.jsonl
  handoff/benchmarks/retrieval_summary.json
"""
import os
import json
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

OUT_DIR = Path("handoff/benchmarks")
OUT_DIR.mkdir(parents=True, exist_ok=True)
RAW_PATH = OUT_DIR / "raw_hits.jsonl"
SUMMARY_PATH = OUT_DIR / "retrieval_summary.json"

HEADERS = {"User-Agent": f"LR-Multiomics-Review/1.0 (mailto:{os.environ.get('CONTACT_EMAIL', 'research@example.org')})"}


def fetch_json(url: str, retries: int = 3, sleep_s: float = 0.25):
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8", errors="replace"))
        except Exception as e:
            if attempt == retries - 1:
                print(f"[WARN] GET failed ({url[:100]}...): {e}", flush=True)
                return None
            time.sleep(sleep_s * (2 ** attempt))
    return None


def fetch_text(url: str, retries: int = 3, sleep_s: float = 0.5):
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except Exception as e:
            if attempt == retries - 1:
                print(f"[WARN] GET text failed ({url[:100]}...): {e}", flush=True)
                return None
            time.sleep(sleep_s * (2 ** attempt))
    return None


def norm_title(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (t or "").lower())


def norm_doi(d: str) -> str:
    if not d:
        return ""
    d = d.strip().lower()
    d = re.sub(r"^https?://(dx\.)?doi\.org/", "", d)
    return d


def reconstruct_openalex_abstract(inv_idx):
    if not inv_idx or not isinstance(inv_idx, dict):
        return ""
    words = []
    for w, positions in inv_idx.items():
        for pos in positions:
            words.append((pos, w))
    words.sort()
    return " ".join(w for _, w in words)


def epmc_citations(pmid: str, tag: str, bench: str):
    hits = []
    page = 1
    while True:
        url = (
            f"https://www.ebi.ac.uk/europepmc/webservices/rest/MED/{pmid}/citations"
            f"?format=json&pageSize=1000&page={page}"
        )
        data = fetch_json(url)
        if not data:
            break
        cits = (data.get("citationList") or {}).get("citation") or []
        if not cits:
            break
        for c in cits:
            hits.append({
                "source_api": "epmc_citations",
                "query_tag": tag,
                "benchmark_hint": bench,
                "pmid": str(c.get("id") or "") if c.get("source") == "MED" else "",
                "epmc_id": str(c.get("id") or ""),
                "epmc_src": str(c.get("source") or ""),
                "doi": norm_doi(c.get("doi") or ""),
                "arxiv_id": "",
                "title": c.get("title") or "",
                "year": str(c.get("pubYear") or ""),
                "journal": c.get("journalAbbreviation") or c.get("journalTitle") or "",
                "authors": c.get("authorString") or "",
                "abstract": "",
                "pub_type": "preprint" if c.get("source") == "PPR" else "article",
                "url": f"https://europepmc.org/article/{c.get('source','')}/{c.get('id','')}",
            })
        if len(cits) < 1000:
            break
        page += 1
        time.sleep(0.2)
    print(f"[epmc_citations] {tag} (PMID {pmid}): {len(hits)}", flush=True)
    return hits


def epmc_search(query: str, tag: str, bench: str, max_pages: int = 5):
    hits = []
    cursor = "*"
    for _ in range(max_pages):
        q = urllib.parse.quote(query)
        c = urllib.parse.quote(cursor)
        url = (
            f"https://www.ebi.ac.uk/europepmc/webservices/rest/search"
            f"?query={q}&format=json&resultType=core&pageSize=100&cursorMark={c}"
        )
        data = fetch_json(url)
        if not data:
            break
        res = (data.get("resultList") or {}).get("result") or []
        if not res:
            break
        for r in res:
            src = r.get("source") or ""
            hits.append({
                "source_api": "epmc_search",
                "query_tag": tag,
                "benchmark_hint": bench,
                "pmid": str(r.get("pmid") or ""),
                "epmc_id": str(r.get("id") or ""),
                "epmc_src": src,
                "doi": norm_doi(r.get("doi") or ""),
                "arxiv_id": "",
                "title": r.get("title") or "",
                "year": str(r.get("pubYear") or ""),
                "journal": r.get("journalTitle") or (r.get("bookOrReportDetails") or {}).get("publisher") or "",
                "authors": r.get("authorString") or "",
                "abstract": r.get("abstractText") or "",
                "pub_type": "preprint" if src == "PPR" else "article",
                "url": f"https://europepmc.org/article/{src}/{r.get('id','')}",
            })
        next_cursor = data.get("nextCursorMark")
        if not next_cursor or next_cursor == cursor or len(res) < 100:
            break
        cursor = next_cursor
        time.sleep(0.2)
    print(f"[epmc_search] {tag}: {len(hits)}", flush=True)
    return hits


def openalex_find_work(search_title: str):
    q = urllib.parse.quote(search_title)
    url = f"https://api.openalex.org/works?search={q}&per-page=5"
    data = fetch_json(url)
    if not data:
        return None
    results = data.get("results") or []
    return results[0] if results else None


def openalex_works_query(filter_or_search: str, tag: str, bench: str, is_filter: bool = True, max_pages: int = 10):
    hits = []
    cursor = "*"
    for _ in range(max_pages):
        param = f"filter={urllib.parse.quote(filter_or_search)}" if is_filter else f"search={urllib.parse.quote(filter_or_search)}"
        url = f"https://api.openalex.org/works?{param}&per-page=200&cursor={urllib.parse.quote(cursor)}"
        data = fetch_json(url)
        if not data:
            break
        res = data.get("results") or []
        if not res:
            break
        for w in res:
            ids = w.get("ids") or {}
            pmid = (ids.get("pmid") or "").replace("https://pubmed.ncbi.nlm.nih.gov/", "")
            doi = norm_doi(w.get("doi") or ids.get("doi") or "")
            loc = w.get("primary_location") or {}
            src = (loc.get("source") or {})
            venue = src.get("display_name") or ""
            wtype = w.get("type") or ""
            is_preprint = (wtype == "preprint") or any(
                k in venue.lower() for k in ["biorxiv", "arxiv", "medrxiv", "research square", "ssrn", "preprint"]
            )
            authors = ", ".join(
                (a.get("author") or {}).get("display_name", "")
                for a in (w.get("authorships") or [])[:6]
            )
            arxiv_id = ""
            for l in (w.get("locations") or []):
                landing = l.get("landing_page_url") or ""
                m = re.search(r"arxiv\.org/(?:abs|pdf)/([0-9]{4}\.[0-9]{4,5})", landing)
                if m:
                    arxiv_id = m.group(1)
                    break
            hits.append({
                "source_api": "openalex",
                "query_tag": tag,
                "benchmark_hint": bench,
                "pmid": pmid,
                "epmc_id": "",
                "epmc_src": "",
                "doi": doi,
                "arxiv_id": arxiv_id,
                "openalex_id": w.get("id") or "",
                "title": w.get("title") or "",
                "year": str(w.get("publication_year") or ""),
                "journal": venue,
                "authors": authors,
                "abstract": reconstruct_openalex_abstract(w.get("abstract_inverted_index")),
                "pub_type": "preprint" if is_preprint else ("proceedings" if "proceedings" in venue.lower() or "neurips" in venue.lower() or "pmlr" in venue.lower() else "article"),
                "url": loc.get("landing_page_url") or (w.get("doi") or w.get("id") or ""),
                "oa_pdf": (w.get("open_access") or {}).get("oa_url") or "",
            })
        next_cursor = (data.get("meta") or {}).get("next_cursor")
        if not next_cursor or len(res) < 200:
            break
        cursor = next_cursor
        time.sleep(0.15)
    print(f"[openalex] {tag}: {len(hits)}", flush=True)
    return hits


def arxiv_search(query: str, tag: str, bench: str, max_results: int = 100):
    hits = []
    q = urllib.parse.quote(query)
    url = f"http://export.arxiv.org/api/query?search_query={q}&start=0&max_results={max_results}"
    xml_text = fetch_text(url)
    if not xml_text:
        return hits
    ns = {"a": "http://www.w3.org/2005/Atom"}
    try:
        root = ET.fromstring(xml_text)
    except Exception as e:
        print(f"[WARN] arXiv XML parse failed ({tag}): {e}", flush=True)
        return hits
    for entry in root.findall("a:entry", ns):
        id_url = (entry.findtext("a:id", "", ns) or "").strip()
        m = re.search(r"arxiv\.org/abs/([0-9]{4}\.[0-9]{4,5}(?:v\d+)?)", id_url)
        arxiv_id = re.sub(r"v\d+$", "", m.group(1)) if m else ""
        title = re.sub(r"\s+", " ", (entry.findtext("a:title", "", ns) or "").strip())
        summary = re.sub(r"\s+", " ", (entry.findtext("a:summary", "", ns) or "").strip())
        published = (entry.findtext("a:published", "", ns) or "")[:4]
        authors = ", ".join(
            (a.findtext("a:name", "", ns) or "").strip()
            for a in entry.findall("a:author", ns)[:6]
        )
        hits.append({
            "source_api": "arxiv",
            "query_tag": tag,
            "benchmark_hint": bench,
            "pmid": "",
            "epmc_id": "",
            "epmc_src": "",
            "doi": "",
            "arxiv_id": arxiv_id,
            "title": title,
            "year": published,
            "journal": "arXiv",
            "authors": authors,
            "abstract": summary,
            "pub_type": "preprint",
            "url": id_url,
            "oa_pdf": f"https://arxiv.org/pdf/{arxiv_id}.pdf" if arxiv_id else "",
        })
    print(f"[arxiv] {tag}: {len(hits)}", flush=True)
    return hits


def main():
    all_hits = []
    meta = {"timestamp_utc": datetime.now(timezone.utc).isoformat(), "anchors": {}, "counts_by_tag": {}}

    # 1. Europe PMC forward citations of known PMIDs
    epmc_cit_seeds = [
        ("32710834", "epmc_cit_B1_Yang2020", "B1"),
        ("31870366", "epmc_cit_B1_LiGuan2019", "B1"),
        ("31410451", "epmc_cit_B1_LiGuan2020_phospho", "B1"),
        ("38438709", "epmc_cit_B2_scLinear2024", "B2"),
        ("40595413", "epmc_cit_B2B3_OpenProblems2025", "B2/B3"),
        ("37738895", "epmc_cit_B3_QianYang2023", "B3"),
        ("37798250", "epmc_cit_B3_CrossmodalNet2023", "B3"),
    ]
    for pmid, tag, bench in epmc_cit_seeds:
        h = epmc_citations(pmid, tag, bench)
        all_hits.extend(h)
        meta["counts_by_tag"][tag] = len(h)

    # 2. Europe PMC keyword searches (includes preprints SRC:PPR)
    epmc_queries = [
        ('("CPTAC" AND "DREAM") AND (protein OR proteogenomic OR proteome)', "epmc_kw_B1_cptac_dream", "B1"),
        ('"ProteogenomicsChallenge" OR "DMIS_PTG" OR "DEARGENpg"', "epmc_kw_B1_dream_teams", "B1"),
        ('("NeurIPS 2021" OR "NeurIPS2021") AND ("predict modality" OR "GEX2ADT" OR "GEX to ADT" OR "CITE-seq" OR "BMMC" OR "surface protein")', "epmc_kw_B2_neurips2021", "B2"),
        ('"GEX2ADT" OR "GEX-to-ADT" OR "GEX to ADT"', "epmc_kw_B2_gex2adt", "B2"),
        ('("Multimodal single cell data integration challenge" OR "sandbox for prediction and integration of DNA, RNA, and proteins")', "epmc_kw_B2_anchor_titles", "B2"),
        ('("Open Problems" OR "NeurIPS 2022" OR "Kaggle") AND ("Multimodal Single-Cell Integration" OR "open-problems-multimodal")', "epmc_kw_B3_kaggle2022", "B3"),
        ('("Kaggle" AND "CITE-seq") AND ("protein" OR "ADT" OR "CD34")', "epmc_kw_B3_kaggle_citeseq", "B3"),
    ]
    for q, tag, bench in epmc_queries:
        h = epmc_search(q, tag, bench)
        all_hits.extend(h)
        meta["counts_by_tag"][tag] = len(h)

    # 3. OpenAlex anchor lookup + forward citations
    oa_anchor_specs = [
        ("B1_Yang2020", "B1", "Community Assessment of the Predictability of Cancer Protein and Phosphoprotein Levels from Genomics and Transcriptomics"),
        ("B2_Lance2022", "B2", "Multimodal single cell data integration challenge: Results and lessons learned"),
        ("B2_Luecken2021", "B2", "A sandbox for prediction and integration of DNA, RNA, and proteins in single cells"),
        ("B2B3_Luecken2025", "B2/B3", "Defining and benchmarking open problems in single-cell analysis"),
    ]
    for key, bench, title_q in oa_anchor_specs:
        w = openalex_find_work(title_q)
        if w:
            oa_id = w.get("id", "")
            short_id = oa_id.split("/")[-1]
            meta["anchors"][key] = {
                "openalex_id": oa_id,
                "title": w.get("title"),
                "year": w.get("publication_year"),
                "doi": w.get("doi"),
                "cited_by_count": w.get("cited_by_count"),
            }
            print(f"[anchor] {key}: {short_id} | {w.get('title')} ({w.get('publication_year')}) | cited_by={w.get('cited_by_count')}", flush=True)
            tag = f"oa_cit_{key}"
            h = openalex_works_query(f"cites:{short_id}", tag, bench, is_filter=True, max_pages=10)
            all_hits.extend(h)
            meta["counts_by_tag"][tag] = len(h)
        else:
            print(f"[WARN] anchor not found: {key}", flush=True)

    # 4. OpenAlex keyword searches for B1/B2/B3
    oa_kw = [
        ('"CPTAC" "DREAM" proteogenomics protein', "oa_kw_B1_cptac_dream", "B1"),
        ('"NeurIPS 2021" "predict modality" CITE-seq', "oa_kw_B2_neurips2021", "B2"),
        ('"GEX2ADT"', "oa_kw_B2_gex2adt", "B2"),
        ('"Open Problems" "Multimodal Single-Cell Integration" CITE-seq', "oa_kw_B3_kaggle2022", "B3"),
        ('"Kaggle" "CITE-seq" "CD34" protein', "oa_kw_B3_kaggle_cd34", "B3"),
    ]
    for q, tag, bench in oa_kw:
        h = openalex_works_query(q, tag, bench, is_filter=False, max_pages=2)
        all_hits.extend(h)
        meta["counts_by_tag"][tag] = len(h)

    # 5. arXiv searches
    arxiv_kw = [
        ('all:"GEX2ADT"', "arxiv_B2_gex2adt", "B2"),
        ('all:"NeurIPS 2021" AND all:"CITE-seq"', "arxiv_B2_neurips2021_citeseq", "B2"),
        ('all:"predict modality" AND all:"BMMC"', "arxiv_B2_predict_modality_bmmc", "B2"),
        ('all:"Open Problems" AND all:"CITE-seq"', "arxiv_B3_openproblems_citeseq", "B3"),
        ('all:"Multimodal Single-Cell Integration" AND (all:"Kaggle" OR all:"NeurIPS")', "arxiv_B3_multimodal_kaggle", "B3"),
        ('all:"CPTAC" AND all:"DREAM" AND all:"protein"', "arxiv_B1_cptac_dream", "B1"),
    ]
    for q, tag, bench in arxiv_kw:
        h = arxiv_search(q, tag, bench, max_results=100)
        all_hits.extend(h)
        meta["counts_by_tag"][tag] = len(h)
        time.sleep(1.0)

    # Write raw_hits.jsonl
    with RAW_PATH.open("w", encoding="utf-8") as f:
        for h in all_hits:
            f.write(json.dumps(h, ensure_ascii=False) + "\n")

    meta["total_raw_hits"] = len(all_hits)
    SUMMARY_PATH.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"\nDONE. Total raw hits: {len(all_hits)} -> {RAW_PATH}", flush=True)


if __name__ == "__main__":
    main()
