#!/usr/bin/env python3
"""Score and select papers per handoff/SELECTION_PROTOCOL.md sec 3 (deterministic, stdlib only).

Run from anywhere:  python3 -I scripts/score_select.py [--subset N] [--out-dir DIR]
Writes SELECTION.tsv and funnel.tsv (default handoff/select/) and logs/score_select.log.
No randomness, no manual overrides; the only judgement input is the hand-check demotion read
from handoff/select/CORE_HANDCHECK.md (rows containing "DEMOTE").

Merge order (later overrides earlier, per key):
  full.jsonl (pool tags) -> screened.jsonl (search tags) -> ft files in ORDER (READ rows only).
Scores (0-2 each): a fit, b recency, c evidence quality (always NA: per-paper appraisal criteria
are not recorded, only aggregate counts), d informativeness, e venue.  total = a+b+d+e (NA -> 0).
"""
import argparse, csv, json, logging, re, sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FT_ORDER = ["ft_dry", "ft_old", "ft_preprint", "ft", "ft3", "ft4", "ft6", "ft7", "ft8"]
EXPECTED_CORE = 15
QUOTA = {"S0": 6, "S1": 12, "S2": 10, "S4": 4}  # upper ends of SELECTION_PROTOCOL sec 1 targets
TOTAL_CAP = 40                                     # upper end of Q8 "approximately 30-40"
THRESHOLD = 5                                      # ">= 6/10" rescaled to max 8 (c is NA): ceil(0.6*8)
PREPRINT_RE = re.compile(r"rxiv|preprint|research square|ssrn", re.I)
log = logging.getLogger("score_select")


def read_jsonl(path):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def parse_bib(path):
    out = {}
    text = Path(path).read_text(encoding="utf-8")
    for _, key, body in re.findall(r"@(\w+)\{([^,]+),(.*?)\n\}", text, re.S):
        out[key] = dict(re.findall(r"(\w+)\s*=\s*\{(.*?)\},?\n", body + "\n"))
    return out


def to_int(v):
    m = re.search(r"\d{4}", str(v or ""))
    return int(m.group()) if m else None


def demoted_keys(path):
    """Keys of rows in CORE_HANDCHECK.md whose text says DEMOTE (first table cell = key)."""
    keys = set()
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.startswith("|") and "DEMOTE" in line:
            keys.add(line.split("|")[1].strip().split()[0])
    return keys


def load_all(root):
    bib = parse_bib(root / "reference/literature/library.bib")
    pmid2bib = {d["pmid"]: k for k, d in bib.items() if d.get("pmid")}
    canon = lambda k: pmid2bib.get(k[4:], k) if k.startswith("pmid") else k
    base, stats = {}, Counter()
    for src, path in (("pool", "handoff/select/full.jsonl"), ("search", "search/screened.jsonl")):
        for x in read_jsonl(root / path):
            k = canon(x["citekey"])
            if k in base:
                stats["dup_tag_rows"] += 1
                continue
            base[k] = dict(x, _src=src)
    cand = {}
    for x in read_jsonl(root / "search/candidates.jsonl"):
        cand.setdefault("pmid" + x["pmid"], x)
    stats["candidate_rows"] = sum(1 for _ in open(root / "search/candidates.jsonl"))
    ft = {}
    for name in FT_ORDER:
        for x in read_jsonl(root / f"search/{name}.jsonl"):
            k = canon(x["key"])
            if x.get("status") != "READ" and ft.get(k, {}).get("status") == "READ":
                continue  # a NO_FULLTEXT stub never overrides an earlier READ row
            ft[k] = dict(x, _file=name)  # otherwise later file overrides earlier
    ev = {}
    with open(root / "handoff/EVIDENCE.tsv", encoding="utf-8") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            ev[r["citekey"]] = r
    return bib, base, cand, ft, ev, stats


def load_appraisal(root):
    """Per-paper appraisal (5 criteria, EVIDENCE.md def.): met count -> c (0-1=0, 2-3=1, 4-5=2; protocol sec 3). 'unclear' counts as not met (lower bound)."""
    out = {}
    for fn, cols in (("APPRAISAL_batch1.tsv", ["c1_leakage_groupwise_split", "c2_linear_baseline_tuned_equally", "c3_nested_cv", "c4_sample_size_sweep", "c5_external_or_prospective"]),
                     ("APPRAISAL_batch2.tsv", ["criterion1", "criterion2", "criterion3", "criterion4", "criterion5"])):
        p = root / "handoff/select" / fn
        if not p.exists():
            continue
        for r in csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"):
            out[r["citekey"]] = sum(1 for c in cols if (r.get(c) or "").strip().lower() == "met")
    return out


def build_row(k, bib, base, cand, ft, ev, demote, appr=None):
    b, f, e = base.get(k), ft.get(k), ev.get(k)
    meta = bib.get(k) or {}
    c = cand.get("pmid" + k[4:]) if k.startswith("pmid") else None
    year = to_int(meta.get("year")) or (to_int(c["year"]) if c else None)
    venue = meta.get("journal") or (c["journal"] if c else "")
    title = meta.get("title") or (c["title"] if c else "")
    read = bool(f and f.get("status") == "READ")
    src = "ft" if read else ("tags" if b else "none")
    tags = f if read else (b or {})
    flags = {x: tags.get(x, "NA") for x in ("c1", "c2", "c3", "c4")}
    core = read and tags.get("core") == "yes"  # strict core needs a full-text read
    tier = str(tags.get("tier", "NA"))
    code = (b or {}).get("exclude_code", "NA")
    role, section = (b or {}).get("role", "NA"), (b or {}).get("section", "NA")
    note = []
    if core and k in demote:
        core, code, section = False, "X2", "S2"  # ADJ in its former section (RNA-only, CHO titer)
        note.append("hand-check demotion (CORE_HANDCHECK.md)")
    if core:
        role, code = "A", ""
        section = "S1" if tier == "1" else "S2"  # tier-2 minimal case is kept only for S2 (sec 2b C1)
    elif not read and tags.get("core") == "yes":
        note.append("abstract-level core flag, never full-text read: not strict core")
    adj = (not core) and all(flags[x] == "yes" for x in ("c2", "c3", "c4"))
    # a: fit
    a = "NA" if not b and not read else 2 if core else 1 if (adj or (code == "" and section not in ("NONE", "NA"))) else 0
    # b: recency (2024+ = 2 per protocol; 2020-2023 = 1 and <=2019 = 0 are this script's reading)
    bscore = "NA" if year is None else 2 if year >= 2024 else 1 if year >= 2020 else 0
    # d: informativeness (contrast/loop result with numbers)
    d = "NA"
    if read and f.get("verdict"):
        has_num = bool(re.search(r"\d", f.get("result", "")))
        d = 0 if f["verdict"] == "not_compared" else (2 if has_num else 1)
    elif e:
        compared = not e["deep_vs_linear_verdict"].lower().startswith("not compared")
        has_num = bool(re.search(r"\d", e["headline_numbers"]))
        loop = role == "D" and e["prospective_vs_retrospective"].lower().startswith("prospective")
        d = 2 if (compared or loop) and has_num else 1 if compared else 0
    # e: venue peer review
    published = read and str(f.get("version", "")).startswith("published")
    preprint = (read and f.get("version") == "preprint") or bool(PREPRINT_RE.search(venue)) or \
        bool(e and "preprint" in e["year_type"])
    if published:
        escore = 2
    elif preprint:
        escore = 0
    elif not venue:
        escore = "NA"
    else:
        escore = 1 if (b or {}).get("venue_ok") == "no" else 2
    n_met = (appr or {}).get(k)
    cscore = "NA" if n_met is None else 0 if n_met <= 1 else 1 if n_met <= 3 else 2
    comps = [a, bscore, cscore, d, escore]
    total = sum(x for x in comps if x != "NA")
    return dict(citekey=k, a=a, b=bscore, c=cscore, d=d, e=escore, total=total,
                section=section, role=role, tier=tier, core="Y" if core else "N", adj="Y" if adj else "N",
                exclude_code=code, year=year if year else "NA", venue=venue, evidence=src,
                title=title[:120], _note=note)


def select(rows):
    """Core always in; then per section (quota) by descending score, tie -> newer; S3 fills the rest."""
    key = lambda r: (-r["total"], -(r["year"] if r["year"] != "NA" else 0), r["citekey"])
    sel = {r["citekey"]: "strict core" for r in rows if r["core"] == "Y"}
    secs = Counter(r["section"] for r in rows if r["core"] == "Y")
    pool = sorted((r for r in rows if r["core"] == "N" and r["total"] >= THRESHOLD and r["a"] != "NA"
                   and r["a"] >= 1 and r["section"] in ("S0", "S1", "S2", "S3", "S4")), key=key)
    for s in ("S0", "S1", "S2", "S4", "S3"):
        cap = (TOTAL_CAP - len(sel)) + secs[s] if s == "S3" else QUOTA[s]
        for r in (p for p in pool if p["section"] == s):
            if secs[s] >= cap or len(sel) >= TOTAL_CAP:
                break
            sel[r["citekey"]] = ("ADJ " if r["adj"] == "Y" else "") + f"score {r['total']}, {s} quota"
            secs[s] += 1
    for r in rows:
        k = r["citekey"]
        r["selected"] = "Y" if k in sel else "N"
        if k in sel:
            reason = sel[k]
        elif r["a"] == "NA":
            reason = "no tag row (untagged)"
        elif r["exclude_code"] not in ("", "NA") and r["adj"] == "N":
            reason = f"excluded {r['exclude_code']}"
        elif r["section"] not in ("S0", "S1", "S2", "S3", "S4"):
            reason = "no section"
        elif r["a"] == 0:
            reason = "fit score 0"
        elif r["total"] < THRESHOLD:
            reason = f"below threshold ({r['total']}<{THRESHOLD})"
        else:
            reason = f"eligible, cut by {r['section']} quota/total cap"
        r["reason"] = "; ".join([reason] + r.pop("_note"))
    return pool, secs


def funnel(rows, base, cand, ft, bib, stats, n_core_raw):
    f = lambda s, n, note="": (s, n, note)
    read = [k for k, x in ft.items() if x.get("status") == "READ"]
    return [
        f("pool_bib_entries", len(bib), "reference/literature/library.bib"),
        f("pool_tagged", sum(1 for x in base.values() if x["_src"] == "pool"), "handoff/select/full.jsonl"),
        f("search_candidate_rows", stats["candidate_rows"], "search/candidates.jsonl"),
        f("search_candidates_unique", len(cand), "unique pmids"),
        f("search_screened_unique", sum(1 for x in base.values() if x["_src"] == "search"), "screened.jsonl"),
        f("deduplicated_union_rows", len(rows), "all rows in SELECTION.tsv"),
        f("passed_screen_exclude_code_empty", sum(1 for r in rows if r["exclude_code"] == ""), "role BG/M/A kept"),
        f("fulltext_assessed", len(ft), "unique keys in ft files"),
        f("fulltext_read", len(read), "status READ"),
        f("fulltext_no_fulltext", len(ft) - len(read), "status NO_FULLTEXT"),
        f("core_before_handcheck", n_core_raw, "ft core=yes"),
        f("strict_core", sum(1 for r in rows if r["core"] == "Y"), "after CORE_HANDCHECK demotion"),
        f("near_core_ADJ", sum(1 for r in rows if r["adj"] == "Y"), "c2,c3,c4 yes, not core"),
        f("selected", sum(1 for r in rows if r["selected"] == "Y"), f"cap {TOTAL_CAP}"),
    ] + [f(f"selected_{s}", sum(1 for r in rows if r["selected"] == "Y" and r["section"] == s))
         for s in ("S0", "S1", "S2", "S3", "S4")] + \
        [f(f"excluded_{c}", n, "exclude_code over all rows") for c, n in sorted(Counter(r["exclude_code"] for r in rows if r["exclude_code"] not in ("", "NA")).items())]


def write_tsv(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--subset", type=int, default=0, help="dry run: first N sorted keys only")
    ap.add_argument("--out-dir", default=str(ROOT / "handoff/select"))
    args = ap.parse_args(argv)
    (ROOT / "logs").mkdir(exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s",
                        handlers=[logging.FileHandler(ROOT / "logs/score_select.log"), logging.StreamHandler()])
    bib, base, cand, ft, ev, stats = load_all(ROOT)
    demote = demoted_keys(ROOT / "handoff/select/CORE_HANDCHECK.md")
    keys = sorted(set(bib) | set(base) | set(ft))
    unknown = [k for k in ft if k not in set(bib) | set(base)]
    if unknown:
        log.warning("ft keys without tag row: %s", unknown)
    if args.subset:
        keys = keys[:args.subset]
    appr = load_appraisal(ROOT)
    rows = [build_row(k, bib, base, cand, ft, ev, demote, appr) for k in keys]
    pool, secs = select(rows)
    rows.sort(key=lambda r: (r["selected"] != "Y", -r["total"], -(r["year"] if r["year"] != "NA" else 0), r["citekey"]))
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    cols = ["citekey", "a", "b", "c", "d", "e", "total", "section", "role", "tier", "selected", "reason",
            "core", "adj", "exclude_code", "year", "venue", "evidence", "title"]
    write_tsv(out / "SELECTION.tsv", cols, [[r[c] for c in cols] for r in rows])
    n_raw = sum(1 for x in ft.values() if x.get("status") == "READ" and x.get("core") == "yes")
    write_tsv(out / "funnel.tsv", ["stage", "n", "note"], funnel(rows, base, cand, ft, bib, stats, n_raw))
    n_core = sum(1 for r in rows if r["core"] == "Y")
    sel = [r for r in rows if r["selected"] == "Y"]
    left = sorted((r for r in pool if r["selected"] == "N"),
                  key=lambda r: (-r["total"], -(r["year"] if r["year"] != "NA" else 0), r["citekey"]))
    log.info("rows=%d core=%d (raw %d, demoted %s) selected=%d per-section=%s",
             len(rows), n_core, n_raw, sorted(demote), len(sel), dict(secs))
    if sel:
        log.info("cut line: lowest selected non-core total=%s",
                 min((r["total"] for r in sel if r["core"] == "N"), default="n/a"))
    for r in left[:10]:
        log.info("best excluded: %s %s total=%s year=%s | %s", r["citekey"], r["section"], r["total"], r["year"], r["reason"])
    if not args.subset and n_core != EXPECTED_CORE:
        log.error("STOP: strict core %d != expected %d", n_core, EXPECTED_CORE)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
