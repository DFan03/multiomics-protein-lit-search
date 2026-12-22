"""Legal OA PDF resolver for the no-fulltext papers: OpenAlex (all locations), Semantic Scholar openAccessPdf, Europe PMC links, arXiv/bioRxiv by DOI.
No Sci-Hub, no paywall bypass, no email sent. Saves paperPDFs/pdf250/<pmid>.pdf if %PDF. Usage: python3 -I scripts/bridge_oa_resolve.py"""
import csv, json, os, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor
UA = {"User-Agent": "Mozilla/5.0 LR-bridge"}
def J(u):
    try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40))
    except Exception: return None
def pdf(u):
    try:
        b = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read()
        return b if b[:5] == b"%PDF-" else None
    except Exception: return None
def cands(pm, doi):
    c = []
    w = J("https://api.openalex.org/works/doi:" + doi) if doi else None
    for l in ((w or {}).get("locations") or []):
        if l.get("pdf_url"): c.append(("openalex", l["pdf_url"]))
    s = J(f"https://api.semanticscholar.org/graph/v1/paper/DOI:{doi}?fields=openAccessPdf,externalIds") if doi else None
    if s and (s.get("openAccessPdf") or {}).get("url"): c.append(("s2", s["openAccessPdf"]["url"]))
    if s and (s.get("externalIds") or {}).get("ArXiv"): c.append(("arxiv", "https://arxiv.org/pdf/" + s["externalIds"]["ArXiv"]))
    e = J("https://www.ebi.ac.uk/europepmc/webservices/rest/search?format=json&resultType=core&query=" + urllib.parse.quote(f"EXT_ID:{pm} AND SRC:MED"))
    r = ((e or {}).get("resultList", {}).get("result") or [{}])[0]
    for u in (r.get("fullTextUrlList", {}) or {}).get("fullTextUrl", []):
        if u.get("documentStyle") == "pdf" and u.get("availability") in ("Free", "Open access"): c.append(("epmc", u["url"]))
    if r.get("pmcid"): c.append(("pmc", f"https://www.ncbi.nlm.nih.gov/pmc/articles/{r['pmcid']}/pdf/"))
    return c
def work(r):
    p = f"paperPDFs/pdf250/{r['pmid']}.pdf"
    if os.path.exists(p): return r["pmid"], "have", ""
    for src, u in cands(r["pmid"], r["doi"]):
        b = pdf(u)
        if b: open(p, "wb").write(b); return r["pmid"], "ok", src
    return r["pmid"], "none", ""
rows = list(csv.DictReader(open("handoff/bridge/pdf250/list.tsv"), delimiter="\t"))
with ThreadPoolExecutor(8) as ex: res = list(ex.map(work, rows))
import collections; print(collections.Counter((s, x) for _, s, x in res))
open("handoff/bridge/pdf250/resolve_results.tsv", "w").write("\n".join("\t".join(x) for x in res))
