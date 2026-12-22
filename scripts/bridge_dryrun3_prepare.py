"""Dry-run PREPARATION (protocol sec 10.1): retrieval + seeded random sample only. No screening, no LLM calls.
Queries: B1 = Q1.1,Q1.3,Q1.4 ; B2 = Q2.3,Q2.4 (iteration-5 strings). PubMed only. Year-sliced because esearch caps at 10,000 IDs per query."""
import csv, json, random, time, re, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
SEED = 20261114; N = 25  # dry run 3: fresh stratified redraw after prompt v2 (DEV-6), 25 focused + 25 broad per branch (DEV-5)
Q = {r[0]: r[1] for r in csv.reader(open("handoff/bridge/queries/queries_iter5.tsv"), delimiter="\t") if r and not r[0].startswith("#")}
BR = {"1": ["Q1.1", "Q1.3", "Q1.4"], "2": ["Q2.3", "Q2.4"]}
def get(url, tries=3):
    for _ in range(tries):
        try: r = urllib.request.urlopen(url, timeout=40).read(); time.sleep(0.4); return r
        except Exception: time.sleep(3)
    raise RuntimeError(url[:120])
def ids(q, y0=2015, y1=2026):
    out = []
    for y in range(y0, y1 + 1):
        u = ("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&retmode=json&retmax=10000&datetype=pdat"
             f"&mindate={y}&maxdate={y}&term=" + urllib.parse.quote(q))
        d = json.loads(get(u))["esearchresult"]; out += d.get("idlist", [])
    return out
def fetch(pm):
    recs = []
    for i in range(0, len(pm), 100):
        x = get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&retmode=xml&id=" + ",".join(pm[i:i+100]))
        for a in ET.fromstring(x).findall(".//PubmedArticle"):
            g = lambda p: (a.findtext(p) or "")
            ab = " ".join("".join(t.itertext()) for t in a.findall(".//Abstract/AbstractText"))
            recs.append({"pmid": g(".//PMID"), "title": "".join(a.find(".//ArticleTitle").itertext()) if a.find(".//ArticleTitle") is not None else "",
                         "abstract": ab, "journal": g(".//Journal/Title"), "year": g(".//PubDate/Year") or g(".//PubDate/MedlineDate")[:4],
                         "doi": next((e.text for e in a.findall(".//ArticleId") if e.get("IdType") == "doi"), "")})
    return recs
random.seed(SEED)
old = {json.loads(l)["pmid"] for d in ("dryrun","dryrun2") for b in "12" for l in open(f"handoff/bridge/{d}/records_b{b}.jsonl")}
log = []
for b, qs in BR.items():
    pool = {}
    for q in qs:
        i = ids(Q[q]); log.append((b, q, len(i))); print(b, q, len(i), flush=True)
        for p in i: pool.setdefault(p, []).append(q)
    pm = sorted(pool); print("branch", b, "unique", len(pm), flush=True)
    log.append((b, "unique_union", len(pm)))
    focused_q = {"1": {"Q1.3", "Q1.4"}, "2": {"Q2.3"}}[b]
    foc = [p for p in pm if set(pool[p]) & focused_q and p not in old]; brd = [p for p in pm if not set(pool[p]) & focused_q and p not in old]
    print("focused", len(foc), "broad-only", len(brd), flush=True)
    pick = random.sample(foc, N) + random.sample(brd, N)
    recs = fetch(pick)
    for r in recs: r["found_by"] = pool[r["pmid"]]
    recs.sort(key=lambda r: r["pmid"])
    with open(f"handoff/bridge/dryrun3/records_b{b}.jsonl", "w") as f:
        for r in recs: f.write(json.dumps(r) + "\n")
with open("handoff/bridge/dryrun3/retrieval_counts.tsv", "w") as f:
    f.write("branch\tquery\tn\n"); [f.write("\t".join(map(str, l)) + "\n") for l in log]
print("done; seed", SEED)
