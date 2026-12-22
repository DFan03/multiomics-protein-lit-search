"""Build pass-2 input: records whose flash tier is core/supporting/context/unclear (or invalid JSON). No API calls.
Writes handoff/bridge/full_pass2/{new,prev}/records_b{1,2}.jsonl and a tier-count table."""
import json, collections
from pathlib import Path
R = Path("handoff/bridge"); OUT = R / "full_pass2"
KEEP = {"core", "supporting", "context", "unclear"}
def load(p):
    return [json.loads(l) for l in open(p) if l.strip()] if Path(p).exists() else []
newp = set()
rows = ["source\tbranch\tn_screened\texclude\tcontext\tsupporting\tcore\tunclear\tinvalid\tto_pass2"]
for src, d in (("new", R / "full"), ("prev", R / "full_prev")):
    for b in "12":
        recs = {r["pmid"]: r for r in load(d / f"records_b{b}.jsonl")}
        scr = {}
        for s in load(d / f"screen_flash_b{b}.jsonl"):
            scr[s["pmid"]] = s  # last wins
        c = collections.Counter(); keep = []
        for pm, s in scr.items():
            v = s.get("verdict") if s.get("valid_json") else None
            t = (v or {}).get("tier", "invalid")
            c[t] += 1
            r = recs.get(pm)
            if r is None: continue
            if t in KEEP or t == "invalid":
                if src == "prev" and r.get("in_new_pool"): continue  # screened via the new pool
                keep.append(dict(r, flash_tier=t))
        o = OUT / src; o.mkdir(parents=True, exist_ok=True)
        (o / f"records_b{b}.jsonl").write_text("".join(json.dumps(k) + "\n" for k in keep))
        rows.append(f"{src}\t{b}\t{len(scr)}\t{c['exclude']}\t{c['context']}\t{c['supporting']}\t{c['core']}\t{c['unclear']}\t{c['invalid']}\t{len(keep)}")
(OUT / "tier_counts.tsv").write_text("\n".join(rows) + "\n"); print("\n".join(rows))
