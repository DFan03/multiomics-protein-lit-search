"""Build the cited-bridge-paper set and bib for the review (rule, fixed before reading results):
B1: quantitative panel, tier core, READ, (parsed direction in nl>lin/lin>nl/tie/intervals_overlap OR external_test=y);
B2: model_type_comparison=y, real data, RoB != high (core+supporting). Authors from PubMed efetch (PMIDs only sent).
Out: reference/review/bridge_refs.bib, handoff/review/bridge_cited_b1.tsv, bridge_cited_b2.tsv"""
import csv, json, os, re, time, urllib.request, xml.etree.ElementTree as ET
os.makedirs("reference/review", exist_ok=True)
r1 = list(csv.DictReader(open("handoff/bridge/full_synth/rows_b1.tsv"), delimiter="\t")); r2 = list(csv.DictReader(open("handoff/bridge/full_synth/rows_b2.tsv"), delimiter="\t"))
A = [r for r in r1 if r["panel"] == "quantitative" and r["tier"] == "core" and (r["direction_sublabel"] in ("nl>lin", "lin>nl", "tie", "intervals_overlap") or r["external_test"] == "y")]
C = [r for r in r2 if r["model_type_comparison"] == "y" and r["real_or_simulated"] in ("real", "real_and_simulated") and r["overall_rob"] != "high"]
rec = {}
for br in (1, 2):
    for s in ("new", "prev"):
        p = f"handoff/bridge/full_pass2/{s}/records_b{br}.jsonl"
        if os.path.exists(p):
            for l in open(p):
                d = json.loads(l); rec[d["pmid"]] = d
ids = sorted({r["pmid"] for r in A + C})
auth = {}
for i in range(0, len(ids), 100):
    ch = ids[i:i + 100]
    u = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&retmode=xml&id=" + ",".join(ch)
    root = ET.fromstring(urllib.request.urlopen(u, timeout=60).read())
    for a in root.findall(".//PubmedArticle"):
        pm = a.findtext(".//PMID"); names = []
        for au in a.findall(".//AuthorList/Author"):
            ln, fn = au.findtext("LastName"), au.findtext("Initials")
            if ln: names.append(f"{ln}, {fn}" if fn else ln)
        auth[pm] = " and ".join(names[:6]) + (" and others" if len(names) > 6 else "")
    time.sleep(0.4)
with open("reference/review/bridge_refs.bib", "w") as f:
    for pm in ids:
        d = rec.get(pm, {}); t = re.sub(r"[{}]", "", d.get("title", ""))
        f.write(f"@article{{pmid{pm},\n  author = {{{auth.get(pm,'')}}},\n  title = {{{t}}},\n  journal = {{{d.get('journal','')}}},\n  year = {{{d.get('year','')}}},\n  doi = {{{d.get('doi','')}}},\n  pmid = {{{pm}}}\n}}\n\n")
for name, rows in (("b1", A), ("b2", C)):
    with open(f"handoff/review/bridge_cited_{name}.tsv", "w", newline="") as f:
        w = csv.writer(f, delimiter="\t"); keys = list(rows[0].keys()); w.writerow(["citekey", "year", "title"] + keys)
        for r in rows:
            d = rec.get(r["pmid"], {}); w.writerow([f"pmid{r['pmid']}", d.get("year", ""), d.get("title", "")] + [str(r[k]).replace("\t", " ").replace("\n", " ") for k in keys])
print(len(A), len(C), len(ids), sum(1 for p in ids if auth.get(p)))
