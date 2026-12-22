#!/usr/bin/env python3
"""Structure per-class metric values + uncertainty for Branch 1 direction coding (BRIDGE_PROTOCOL sec 9.2).

For every READ+valid Branch 1 json with digits in result_per_class_as_reported, DeepSeek pro receives ONLY that
paper's extracted fields+quotes (no paper text, no hypothesis) and returns strict JSON. Every number must appear
(as a numeric token) in the quote given for it, and every quote must be a normalised substring of the
extraction's own values/quotes; rows failing this are rejected, never repaired. Missing -> NA (empty cell).
SD/SE: the verbatim spread is used as value +/- spread (lo/hi derived, flagged in uncertainty_type column).

Run: python3 -I scripts/bridge_direction_structure.py [--workers 30] [--limit N] [--sids A,B]
       [--extract-dir handoff/bridge/full_extract] [--outdir handoff/bridge/full_synth] [--cache-dir DIR]
Out: <outdir>/direction_overrides.tsv (for bridge_synthesis.py --direction-overrides),
     <outdir>/direction_overrides_rejected.tsv, <outdir>/direction_structure_summary.json, log in logs/.
Resumable: per-paper cache (<outdir>/direction_cache/<sid>.json); failed/empty replies are not cached and are
re-tried on the next run.
"""
import argparse, csv, glob, json, logging, os, re, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor, as_completed

DS = os.environ.get("SCREENING_API_CMD", "screening_api.py")  # DEV-12: secondary LLM replaces DeepSeek pro
LOG = logging.getLogger("dirstruct")
UTYPES = {"CI", "SD", "SE", "range", "IQR", "none"}
NUMTOK = re.compile(r"(?<![\d.])[-+]?(?:\d+\.?\d*|\.\d+)")
COLS = ["branch", "sid", "higher_better", "lin_value", "lin_lo", "lin_hi", "nl_value", "nl_lo", "nl_hi",
        "interval_reported", "same_split_confirmed", "metric", "lin_model", "nl_model", "lin_uncertainty_type",
        "nl_uncertainty_type", "lin_quote", "nl_quote"]

PROMPT = """You get the structured extraction (fields with value and verbatim quote) of ONE paper comparing linear and
non-linear models. Use ONLY this JSON. Never guess: if a number or interval is not literally in it, use null.
Return STRICT JSON only (no prose, no code fence):
{"metric": str, "higher_is_better": true|false|null,
 "best_linear": {"model": str|null, "value": num|null, "uncertainty_type": "CI"|"SD"|"SE"|"range"|"IQR"|"none",
                 "low": num|null, "high": num|null, "spread": num|null, "quote": str},
 "best_nonlinear": {same keys},
 "same_split_confirmed": true|false|null}
Rules: best_* = the best-performing model of that class on the headline metric (same metric, same data, same
split for both classes). Numbers exactly as written in the text (no rescaling, no rounding, no percent<->fraction
conversion). low/high = lower/upper bound of a CI/range/IQR as written. For SD or SE put the printed SD/SE in
"spread" and leave low/high null. "quote" = ONE verbatim span copied from the extraction that contains the value
and every interval number of that class. same_split_confirmed = true only if the extraction states both classes
were evaluated on the same split/CV folds.
EXTRACTION:
"""


def norm(s):
    s = str(s).lower().replace("−", "-").replace("–", "-").replace("—", "-").replace("±", "±")
    return re.sub(r"\s+", "", s)


def fields_of(d):
    """{name: (value, quote)} of the extraction, parenthesised key suffix stripped."""
    out = {}
    for k, v in ((d.get("extraction") or {}).get("fields") or {}).items():
        if isinstance(v, dict):
            out[re.sub(r"\s*\(.*", "", k)] = (str(v.get("value", "")).strip(), str(v.get("quote", "")).strip())
    return out


def has_quant(F):
    return bool(re.search(r"\d", F.get("result_per_class_as_reported", ("", ""))[0]))


def parse_reply(text):
    """Extract the JSON object from a delegate reply (strip trailer/fences). None if unusable."""
    text = re.sub(r"\[(?:usage|llm_usage|deepseek_usage)\].*", "", text or "").strip()
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    i, j = text.find("{"), text.rfind("}")
    if i < 0 or j <= i:
        return None
    try:
        o = json.loads(text[i:j + 1])
    except ValueError:
        return None
    return o if isinstance(o, dict) else None


def _num(x):
    if x is None or isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return float(x)
    raise ValueError(f"non-numeric {x!r}")


def num_in_quote(x, quote):
    return any(abs(float(t) - x) < 1e-12 for t in NUMTOK.findall(norm(quote).replace(",", " ")))


def verify_class(c, hay, which):
    """-> (dict value/lo/hi/utype/quote/model, reason or None). Reject on any unverifiable number."""
    if not isinstance(c, dict):
        return None, f"{which}:not_object"
    try:
        v, lo, hi, sp = (_num(c.get(k)) for k in ("value", "low", "high", "spread"))
    except ValueError as e:
        return None, f"{which}:{e}"
    ut = c.get("uncertainty_type", "none")
    if ut not in UTYPES:
        return None, f"{which}:bad_uncertainty_type {ut!r}"
    q = str(c.get("quote") or "")
    if v is None:
        return dict(value=None, lo=None, hi=None, utype=ut, quote="", model=c.get("model")), None
    if not q.strip() or norm(q) not in hay:
        return None, f"{which}:quote_not_in_extraction"
    for name, x in (("value", v), ("low", lo), ("high", hi), ("spread", sp)):
        if x is not None and not num_in_quote(x, q):
            return None, f"{which}:{name}={x}_not_in_quote"
    if ut in ("SD", "SE") and sp is not None:
        lo, hi = v - sp, v + sp
    if lo is not None and hi is not None and lo > hi:
        return None, f"{which}:low>high"
    if ut == "none" or ut in ("SD", "SE") and sp is None:
        lo = hi = None
    return dict(value=v, lo=lo, hi=hi, utype=ut, quote=q, model=c.get("model")), None


def build_row(sid, o, F):
    """-> (override row dict | None, reject reason | None). F = fields_of(json)."""
    hay = norm(" ".join(v + " " + q for v, q in F.values()))
    lin, r1 = verify_class(o.get("best_linear"), hay, "lin")
    nl, r2 = verify_class(o.get("best_nonlinear"), hay, "nl")
    if r1 or r2:
        return None, ";".join(x for x in (r1, r2) if x)
    if lin["value"] is None or nl["value"] is None:
        return None, "incomplete:value_missing_for_a_class"
    hb = o.get("higher_is_better")
    f = lambda x: "" if x is None else f"{x:.10g}"
    ss = o.get("same_split_confirmed")
    return dict(branch="1", sid=sid, higher_better={True: "y", False: "n"}.get(hb, ""),
                lin_value=f(lin["value"]), lin_lo=f(lin["lo"]), lin_hi=f(lin["hi"]),
                nl_value=f(nl["value"]), nl_lo=f(nl["lo"]), nl_hi=f(nl["hi"]),
                interval_reported="y" if (lin["utype"] != "none" or nl["utype"] != "none") else "n",
                same_split_confirmed={True: "y", False: "n"}.get(ss, ""), metric=str(o.get("metric") or ""),
                lin_model=lin["model"] or "", nl_model=nl["model"] or "", lin_uncertainty_type=lin["utype"],
                nl_uncertainty_type=nl["utype"], lin_quote=lin["quote"], nl_quote=nl["quote"]), None


def call_model(sid, F, max_tokens, timeout):
    payload = json.dumps({k: {"value": v, "quote": q} for k, (v, q) in F.items()}, ensure_ascii=False)
    try:
        p = subprocess.run(["python3", DS, "-", "--model", os.environ.get("SCREENING_MODEL", "secondary"), "--max-tokens", str(max_tokens)], input=PROMPT + payload, capture_output=True, text=True, timeout=timeout + 60)
    except subprocess.TimeoutExpired:
        return None, "timeout"
    if p.returncode != 0:
        return None, f"rc{p.returncode}:{p.stderr[-200:]}"
    o = parse_reply(p.stdout)
    return (o, None) if o else (None, "empty_or_unparseable_reply")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--extract-dir", default="handoff/bridge/full_extract")
    ap.add_argument("--outdir", default="handoff/bridge/full_synth")
    ap.add_argument("--cache-dir")
    ap.add_argument("--workers", type=int, default=30, help="<=40 (DeepSeek concurrency cap 50)")
    ap.add_argument("--max-tokens", type=int, default=16000)
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--sids", help="comma list of sids")
    ap.add_argument("--log", default="logs/direction_structure.log")
    a = ap.parse_args()
    if not 1 <= a.workers <= 40:
        sys.exit("--workers must be 1..40")
    if a.max_tokens < 16000:
        sys.exit("--max-tokens must be >=16000")
    os.makedirs(os.path.dirname(a.log) or ".", exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", handlers=[logging.FileHandler(a.log), logging.StreamHandler()])
    os.makedirs(a.outdir, exist_ok=True)
    cache = a.cache_dir or os.path.join(a.outdir, "direction_cache")
    os.makedirs(cache, exist_ok=True)
    want = set(a.sids.split(",")) if a.sids else None

    todo = {}
    for p in sorted(glob.glob(f"{a.extract_dir}/b1/*.json")):
        try:
            d = json.load(open(p))
        except Exception as e:
            LOG.warning("unreadable %s: %s", p, e)
            continue
        sid = str(d.get("sid", os.path.basename(p)[:-5]))
        if d.get("status") != "READ" or d.get("valid") is not True or (want and sid not in want):
            continue
        F = fields_of(d)
        if has_quant(F):
            todo[sid] = F
    if a.limit:
        todo = dict(list(todo.items())[:a.limit])
    LOG.info("eligible papers %d, workers %d, cache %s", len(todo), a.workers, cache)

    replies, failed, t0, lock, done = {}, {}, time.time(), threading.Lock(), [0]

    def work(sid):
        cp = os.path.join(cache, sid + ".json")
        if os.path.exists(cp):
            return sid, json.load(open(cp)), None, True
        o, err = call_model(sid, todo[sid], a.max_tokens, a.timeout)
        if o:
            json.dump(o, open(cp, "w"), ensure_ascii=False)
        return sid, o, err, False

    with ThreadPoolExecutor(a.workers) as ex:
        for fut in as_completed([ex.submit(work, s) for s in todo]):
            sid, o, err, cached = fut.result()
            with lock:
                done[0] += 1
                (replies.__setitem__(sid, o) if o else failed.__setitem__(sid, err))
                el = time.time() - t0
                LOG.info("%d/%d (%.0f%%) elapsed %.0fs ETA %.0fs sid %s %s", done[0], len(todo), 100 * done[0] / len(todo), el,
                         el / done[0] * (len(todo) - done[0]), sid, "cached" if cached else (err or "ok"))

    rows, rej = [], []
    for sid, o in sorted(replies.items()):
        r, why = build_row(sid, o, todo[sid])
        (rows.append(r) if r else rej.append(dict(sid=sid, reason=why)))
    rej += [dict(sid=s, reason="API_FAILED:" + str(e).replace("\t", " ").replace("\n", " ")) for s, e in sorted(failed.items())]
    for path, cols, data in ((os.path.join(a.outdir, "direction_overrides.tsv"), COLS, rows),
                             (os.path.join(a.outdir, "direction_overrides_rejected.tsv"), ["sid", "reason"], rej)):
        with open(path, "w", newline="") as fh:
            w = csv.DictWriter(fh, cols, delimiter="\t", extrasaction="ignore")
            w.writeheader()
            w.writerows(data)
    summ = dict(eligible=len(todo), replies_ok=len(replies), api_failed_or_empty=len(failed), accepted_rows=len(rows),
                rejected_rows=len(rej) - len(failed), workers=a.workers, seconds=round(time.time() - t0))
    json.dump(summ, open(os.path.join(a.outdir, "direction_structure_summary.json"), "w"), indent=1)
    LOG.info("summary %s", summ)


if __name__ == "__main__":
    main()
