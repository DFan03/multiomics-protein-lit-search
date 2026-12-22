"""Full-run agreement sample (protocol sec 6.2/6.4, DEV-9): secondary LLM blind reference vs flash (and pro) tiers.
Usage:
  python3 scripts/bridge_refsample.py draw                  -> handoff/bridge/full_ref/{sample.jsonl,blind.jsonl}
  python3 scripts/bridge_refsample.py ref [--limit N]       -> full_ref/ref.jsonl (resumable; secondary LLM via SCREENING_API_CMD)
  python3 scripts/bridge_refsample.py score                 -> full_ref/RESULT.md
Sources: new = full/ (B1,B2), prev = full_prev/ (B1 only). Strata per (source, branch): 40 random flash-exclude,
up to 20 each of context, supporting, core+unclear(+invalid). Reference is a single LLM: agreement = consistency, not validation."""
import argparse, hashlib, json, os, random, re, subprocess, sys, tempfile, time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SEED = 20261201
ROOT = Path("handoff/bridge")
OUT = ROOT / "full_ref"
PROMPT = ROOT / "dryrun3/prompt_pass1.txt"
SCOPE = ROOT / "dryrun3/scope_for_prompts.md"
PROMPT_SHA = "a266637b5a0c86d6"
SOURCES = {"new": (ROOT / "full", ROOT / "full_pass2/new", "12"), "prev": (ROOT / "full_prev", ROOT / "full_pass2/prev", "1")}
N_EXCL, N_OTHER = 40, 20
STRATA = ["exclude", "context", "supporting", "core_unclear"]
INCLUDE = {"core", "supporting"}
BRANCH_TXT = {"1": "Branch 1 (linear vs non-linear omics prediction)", "2": "Branch 2 (dry-wet loop)"}


def read_jsonl(p):
    p = Path(p)
    if not p.exists():
        return []
    out = []
    for line in p.read_text().splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            pass  # truncated tail line
    return out


def stratum(rec):
    """Flash tier -> stratum name. Invalid/missing verdicts go with unclear (pass 2 re-screens them too)."""
    t = (rec.get("verdict") or {}).get("tier") if rec.get("valid_json") else None
    if t in ("exclude", "context", "supporting"):
        return t
    return "core_unclear"


def draw_sample(pools, banned, seed=SEED, n_excl=N_EXCL, n_other=N_OTHER):
    """pools: {(source, branch): [screen records with 'pmid']}. Returns list of sampled dicts (flash tier stored separately)."""
    rng = random.Random(seed)
    out = []
    for key in sorted(pools):
        by = defaultdict(list)
        for r in sorted(pools[key], key=lambda r: r["pmid"]):
            if r["pmid"] not in banned:
                by[stratum(r)].append(r)
        for s in STRATA:
            cand = by[s]
            k = min(len(cand), n_excl if s == "exclude" else n_other)
            for r in rng.sample(cand, k):
                out.append({"source": key[0], "branch": key[1], "pmid": r["pmid"], "stratum": s,
                            "flash_tier": (r.get("verdict") or {}).get("tier") if r.get("valid_json") else "invalid"})
    return out


def assign_sids(sample, seed=SEED):
    """Shuffle (logged seed+1) and label R0001..; returns new list of dicts with 'sid'."""
    order = list(range(len(sample)))
    random.Random(seed + 1).shuffle(order)
    return [{"sid": f"R{i:04d}", **sample[j]} for i, j in enumerate(order, 1)]


def blind_rows(sample, records):
    """Blind rows (sid, branch, record text) with no flash/stratum/source info. sample must carry sid."""
    rows = []
    for s in sample:
        r = records[(s["source"], s["branch"], s["pmid"])]
        rows.append({"sid": s["sid"], "branch": s["branch"], "pmid": s["pmid"], "title": r.get("title", ""),
                     "abstract": r.get("abstract", ""), "journal": r.get("journal", ""), "year": r.get("year", "")})
    return rows


def cmd_draw(_):
    banned = {r["pmid"] for d in ROOT.glob("dryrun*") if d.is_dir() for f in d.glob("records_b*.jsonl") for r in read_jsonl(f)}
    pools, records = {}, {}
    for src, (d, _p, brs) in SOURCES.items():
        for b in brs:
            f = d / f"screen_flash_b{b}.jsonl"
            if f.exists():
                pools[(src, b)] = read_jsonl(f)
                for r in read_jsonl(d / f"records_b{b}.jsonl"):
                    records[(src, b, r["pmid"])] = r
    sample = draw_sample(pools, banned)
    sample = assign_sids([s for s in sample if (s["source"], s["branch"], s["pmid"]) in records])
    OUT.mkdir(parents=True, exist_ok=True)
    for name, rows in (("sample.jsonl", sample), ("blind.jsonl", blind_rows(sample, records))):
        (OUT / name).write_text("".join(json.dumps(r) + "\n" for r in rows))
    cnt = defaultdict(int)
    for s in sample:
        cnt[(s["source"], s["branch"], s["stratum"])] += 1
    print(f"seed {SEED} (shuffle seed {SEED + 1}); banned dry-run pmids {len(banned)}; sampled {len(sample)}")
    for k in sorted(cnt):
        print("  ", *k, cnt[k])


def parse_ref(out):
    """Return (verdict dict or None, usage dict or None, served_ok)."""
    u = re.search(r"\[(?:usage|llm_usage|deepseek_usage)\] (\{.*\})", out)
    usage = json.loads(u.group(1)) if u else None
    body = re.split(r"\[(?:usage|llm_usage|deepseek_usage)\]", out)[0]
    m = re.search(r"\{.*\}", body, re.S)
    try:
        j = json.loads(m.group(0)) if m else None
    except json.JSONDecodeError:
        j = None
    if j is not None and j.get("tier") not in ("core", "supporting", "context", "exclude", "unclear"):
        j = None
    ref_tag = os.environ.get("REF_MODEL_TAG", "ref").lower()
    return j, usage, bool(usage and ref_tag in str(usage.get("model", "")).lower())


def ref_one(row, tmpl):
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        f.write(f"PMID {row['pmid']}\nTitle: {row['title']}\nJournal/year: {row['journal']} {row['year']}\nAbstract: {row['abstract'] or '[none]'}\n")
    task = tmpl.replace("BRANCH_PLACEHOLDER", BRANCH_TXT[row["branch"]])
    try:
        for attempt in (1, 2):
            p = subprocess.run(["python3", os.environ.get("SCREENING_API_CMD", "screening_api.py"), task, "-c", str(SCOPE), "-c", f.name,
                                "--model", os.environ.get("REF_MODEL", "ref"), "--max-tokens", "8000"], capture_output=True, text=True)
            j, usage, served = parse_ref(p.stdout)
            trunc = bool(usage and usage.get("output", 0) >= 8000)
            if j is not None and served and not trunc:
                break
            time.sleep(2)
    finally:
        os.unlink(f.name)
    ok = j is not None and served and not trunc
    return {"sid": row["sid"], "valid": ok, "verdict": j, "served_ref": served, "truncated": trunc, "usage": usage,
            "raw": None if ok else p.stdout[:500] + p.stderr[:300], "attempts": attempt}


def cmd_ref(a):
    tmpl = PROMPT.read_text()
    sha = hashlib.sha256(tmpl.encode()).hexdigest()[:16]
    assert sha == PROMPT_SHA, f"prompt sha {sha} != {PROMPT_SHA}"
    rows = read_jsonl(OUT / "blind.jsonl")
    done = {r["sid"] for r in read_jsonl(OUT / "ref.jsonl") if r.get("valid")}
    todo = [r for r in rows if r["sid"] not in done][: a.limit]
    print(f"prompt sha {sha}; to do {len(todo)} of {len(rows)}", flush=True)
    n_ok = n_bad = 0
    t0 = time.time()
    with ThreadPoolExecutor(8) as ex, open(OUT / "ref.jsonl", "a") as f:
        for res in ex.map(lambda r: ref_one(r, tmpl), todo):
            f.write(json.dumps(res) + "\n"); f.flush()
            n_ok += res["valid"]; n_bad += not res["valid"]
            if (n_ok + n_bad) % 10 == 0:
                print(f"{n_ok + n_bad}/{len(todo)} failed {n_bad} elapsed {time.time() - t0:.0f}s", flush=True)
    print(f"done ok {n_ok} failed(empty/truncated/wrong-model/invalid) {n_bad}")


def kappa(a, b, c, d):
    """2x2: a=both include, b=ref inc/test not, c=ref not/test inc, d=both not. Cohen's kappa (None if undefined)."""
    n = a + b + c + d
    if n == 0:
        return None
    po = (a + d) / n
    pe = ((a + b) * (a + c) + (c + d) * (b + d)) / n ** 2
    return None if pe == 1 else (po - pe) / (1 - pe)


def compare(pairs):
    """pairs: list of (ref_tier, test_tier). Binary include = core|supporting."""
    a = b = c = d = 0
    for rt, tt in pairs:
        ri, ti = rt in INCLUDE, tt in INCLUDE
        a += ri and ti; b += ri and not ti; c += ti and not ri; d += not ri and not ti
    n = a + b + c + d
    return {"n": n, "tp": a, "fn": b, "fp": c, "tn": d, "agree": (a + d) / n if n else None,
            "kappa": kappa(a, b, c, d), "sens": a / (a + b) if a + b else None, "ref_inc": a + b}


def load_tiers(path_by_src, model="pro"):
    """{(source, branch, pmid): tier} from screen_{model}_b*.jsonl; invalid -> 'invalid'."""
    out = {}
    for src, d in path_by_src.items():
        for b in "12":
            for r in read_jsonl(Path(d) / f"screen_{model}_b{b}.jsonl"):
                out[(src, b, r["pmid"])] = (r.get("verdict") or {}).get("tier") if r.get("valid_json") else "invalid"
    return out


def fmt(x, p=2):
    return "NA" if x is None else (f"{x:.{p}f}" if isinstance(x, float) else str(x))


def miss_table(rows):
    """Reference core/supporting records flash put in exclude/context (sec 6.2 trigger input)."""
    return [r for r in rows if r["ref_tier"] in INCLUDE and r["flash_tier"] in ("exclude", "context")]


def build_report(rows, n_failed=0, n_sample=None):
    L = ["# Full-run agreement sample: secondary LLM blind reference vs flash / pro (DEV-9)", "",
         f"Seed {SEED}; prompt v2 sha256 {PROMPT_SHA}. Reference = single secondary LLM: agreement is consistency, not validation.",
         f"Reference screened {len(rows)} of {n_sample if n_sample is not None else 'NA'} sampled; failed/empty/truncated {n_failed}.",
         "Stratified sample (40 flash-exclude, <=20 per other stratum): raw agreement/kappa are NOT population estimates; sensitivity on reference-includes is the stratum-robust figure.", ""]
    groups = [("all", rows)] + [(f"{s}/B{b}", [r for r in rows if r["source"] == s and r["branch"] == b])
                                for s, b in sorted({(r["source"], r["branch"]) for r in rows})]
    for name, tier_key, sub in (("flash", "flash_tier", None), ("pro", "pro_tier", "pro")):
        L += [f"## {name} vs reference (include = core|supporting)", "", "| group | n | ref include | TP | FN | FP | TN | agree | kappa | sensitivity |", "|---|---|---|---|---|---|---|---|---|---|"]
        for g, rs in groups:
            if sub:
                rs = [r for r in rs if r.get("pro_tier")]
            c = compare([(r["ref_tier"], r[tier_key]) for r in rs])
            L.append(f"| {g} | {c['n']} | {c['ref_inc']} | {c['tp']} | {c['fn']} | {c['fp']} | {c['tn']} | {fmt(c['agree'])} | {fmt(c['kappa'])} | {fmt(c['sens'])} ({c['tp']}/{c['ref_inc']}) |")
        if sub:
            L += ["", "Pro screened only unclear / flash-core / malformed records in pass 2, so n here covers those only (not comparable to flash n)."]
        L.append("")
    L += ["## Stratum re-screen trigger (sec 6.2)", "",
          "Trigger = >=1 reference-CORE record in flash-exclude or flash-context for a (source, branch). Reference-supporting misses are listed too (informational).", "",
          "| source/branch | stratum | ref-screened n | ref core | ref supporting | triggered | rule-of-3 upper bound if 0 includes |", "|---|---|---|---|---|---|---|"]
    for s, b in sorted({(r["source"], r["branch"]) for r in rows}):
        for st in ("exclude", "context"):
            rs = [r for r in rows if r["source"] == s and r["branch"] == b and r["flash_tier"] == st]
            nc = sum(r["ref_tier"] == "core" for r in rs); ns = sum(r["ref_tier"] == "supporting" for r in rs)
            r3 = f"{3 / len(rs):.3f}" if rs and nc + ns == 0 else "-"
            L.append(f"| {s}/B{b} | {st} | {len(rs)} | {nc} | {ns} | {'YES' if nc else 'no'} | {r3} |")
    miss = miss_table(rows)
    L += ["", f"## Reference core/supporting records flash put in exclude/context ({len(miss)})", ""]
    L += ["| source | branch | pmid | flash | reference | ref reason |", "|---|---|---|---|---|---|"]
    L += [f"| {r['source']} | {r['branch']} | {r['pmid']} | {r['flash_tier']} | {r['ref_tier']} | {r.get('ref_reason', '')[:120]} |" for r in miss]
    L.append("")
    return "\n".join(L)


def cmd_score(_):
    sample = {r["sid"]: r for r in read_jsonl(OUT / "sample.jsonl")}
    refs = {r["sid"]: r for r in read_jsonl(OUT / "ref.jsonl") if r.get("valid")}
    n_failed = len({r["sid"] for r in read_jsonl(OUT / "ref.jsonl")} - set(refs))
    pro = load_tiers({"new": SOURCES["new"][1], "prev": SOURCES["prev"][1]})
    rows = []
    for sid, rf in refs.items():
        s = sample[sid]
        rows.append({**s, "ref_tier": rf["verdict"]["tier"], "ref_reason": rf["verdict"].get("reason", ""),
                     "pro_tier": pro.get((s["source"], s["branch"], s["pmid"]))})
    (OUT / "RESULT.md").write_text(build_report(rows, n_failed, len(sample)))
    print(f"wrote {OUT / 'RESULT.md'} ({len(rows)} scored, {n_failed} failed)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("draw").set_defaults(fn=cmd_draw)
    r = sp.add_parser("ref"); r.add_argument("--limit", type=int, default=None); r.set_defaults(fn=cmd_ref)
    sp.add_parser("score").set_defaults(fn=cmd_score)
    a = ap.parse_args()
    a.fn(a)
