"""Scripted known-item capture test (BRIDGE_PROTOCOL_REV2 sec 4.3). Hit counts and ID matching only; no abstract is read, no record set is kept.
Usage: python3 scripts/bridge_capture_test.py   (reads protocol queries + queries/known_items[_all].tsv)"""
import re, csv, json, time, sys, urllib.parse, urllib.request
P = "handoff/bridge/BRIDGE_PROTOCOL_REV2.md"
KI = sys.argv[1] if len(sys.argv) > 1 else "handoff/bridge/queries/known_items.tsv"
TAG = sys.argv[3] if len(sys.argv) > 3 else "run1"
OUT = f"handoff/bridge/queries/known_item_test_{TAG}.tsv"
HITS = f"handoff/bridge/queries/hit_counts_{TAG}.tsv"
txt = open(P).read()
ml = re.search(r"\*\*ML block\*\* = `(.*?)`", txt).group(1)
lin = re.search(r"\*\*LIN block\*\* = `(.*?)`", txt).group(1)
sec = txt.split("### 4.2")[1].split("### 4.3")[0]
queries = {}
for line in sec.splitlines():
    m = re.match(r"\|\s*(Q[12]\.\d+)[^|]*\|(.*)\|\s*$", line)
    if not m: continue
    qid, rest = m.group(1), m.group(2)
    q = rest.split("|")[-1].strip()
    if qid in ("Q1.10", "Q2.9") or q.startswith("arXiv"): continue
    q = q.split(". The term")[0].replace("LIN block", lin).replace("ML block", ml)
    queries[qid] = q
def get(url):
    for i in range(3):
        try: return json.load(urllib.request.urlopen(url, timeout=25))
        except Exception as e: time.sleep(2)
    return None
def pubmed(q):
    d = get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&retmode=json&retmax=10000&term=" + urllib.parse.quote(q))
    time.sleep(0.4)
    r = d["esearchresult"] if d else {}
    return int(r.get("count", -1)), set(r.get("idlist", []))
def strip_mesh(q): 
    q = re.sub(r'\s+OR\s+"[^"]+"\[Mesh\]', "", q); q = re.sub(r'"[^"]+"\[Mesh\]\s+OR\s+', "", q)
    return q
def epmc(q, cap=2000):
    base = "https://www.ebi.ac.uk/europepmc/webservices/rest/search?format=json&resultType=lite&pageSize=1000&query=" + urllib.parse.quote("TITLE_ABS:(" + strip_mesh(q) + ") AND (PUB_YEAR:[2008 TO 2026])")
    cur, dois, n = "*", set(), None
    while len(dois) < cap:
        print('   epmc page, dois so far', len(dois), flush=True)
        d = get(base + "&cursorMark=" + urllib.parse.quote(cur)); time.sleep(0.3)
        if not d: break
        n = d["hitCount"]
        for r in d["resultList"]["result"]:
            if r.get("doi"): dois.add(r["doi"].lower())
        nxt = d.get("nextCursorMark")
        if not nxt or nxt == cur or not d["resultList"]["result"]: break
        cur = nxt
    return n, dois
if len(sys.argv) > 2 and sys.argv[2] != "-":
    queries = {r[0]: r[1].replace("LIN block", lin).replace("ML block", ml) for r in csv.reader(open(sys.argv[2]), delimiter="\t") if r and not r[0].startswith("#")}
items = list(csv.DictReader(open(KI), delimiter="\t"))
pm = {}
for it in items:
    d = get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&retmode=json&term=" + urllib.parse.quote(it["doi"] + "[AID]")); time.sleep(0.4)
    ids = d["esearchresult"].get("idlist", []) if d else []
    pm[it["citekey"]] = ids[0] if ids else ""
    print('pmid', it['citekey'], pm[it['citekey']] or 'NOT FOUND', flush=True)
res = {}  # (branch, query) -> (pubmed ids, epmc dois)
hits = []
for qid, q in queries.items():
    n1, ids = pubmed(q); n2, dois = epmc(q)
    hits.append((qid, n1, n2, len(dois)))
    res[qid] = (ids, dois)
    print(qid, "pubmed", n1, "epmc", n2, "(dois fetched %d)" % len(dois), flush=True)
with open(HITS, "w") as f:
    f.write("query\tpubmed_hits\tepmc_hits\tepmc_dois_fetched\n")
    for h in hits: f.write("\t".join(map(str, h)) + "\n")
with open(OUT, "w") as f:
    f.write("branch\tcitekey\tcounted\tpmid\tcaptured\tcaptured_by_pubmed\tcaptured_by_epmc\tqueries\n")
    for it in items:
        b = it["branch"]; k = it["citekey"]; pid = pm[k]; doi = it["doi"].lower()
        qs_p = [q for q in queries if q.startswith("Q%s." % b) and pid and pid in res[q][0]]
        qs_e = [q for q in queries if q.startswith("Q%s." % b) and doi in res[q][1]]
        cap = "yes" if (qs_p or qs_e) else "no"
        f.write(f"{b}\t{k}\t{it['counted_in_capture']}\t{pid}\t{cap}\t{'yes' if qs_p else 'no'}\t{'yes' if qs_e else 'no'}\t{','.join(sorted(set(qs_p+qs_e)))}\n")
for b in "12":
    rows = [r for r in csv.DictReader(open(OUT), delimiter="\t") if r["branch"] == b and r["counted"] == "yes"]
    c = sum(r["captured"] == "yes" for r in rows)
    print(f"Branch {b}: captured {c}/{len(rows)} = {100*c/max(len(rows),1):.0f}% (target >=90%)")
