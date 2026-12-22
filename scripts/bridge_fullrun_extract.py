"""Full run PASS 4/6 (BRIDGE_PROTOCOL 7, 7A): DeepSeek pro extracts + RoB from OPEN full text of shortlisted records.

Usage:
  python3 -I scripts/bridge_fullrun_extract.py --pmids LIST --branch 1|2 --outdir DIR [--workers 30] [--limit N]
LIST: one PMID per line, "sid<TAB>pmid" per line, or jsonl with "pmid" (optional "sid"/"id"). '#' lines ignored.
Output: DIR/<sid>.json (resumable cache; READ / NO_FULLTEXT are final, BAD_JSON / INVALID are retried on rerun,
        add --no-retry-failed to keep them), DIR/<sid>.txt (text sent), DIR/extraction.tsv (rebuilt from all jsons),
        log to logs/fullrun_extract_b<branch>.log (stdout lines).
Full text: Europe PMC open XML; fallback NCBI PMC OA efetch (PMCID known) and bioRxiv JATS (10.1101 DOI). No paywall access.
Empty/invalid model replies are stored valid=false and counted; an alarm is printed if the rate is high (credit exhaustion)."""
import argparse, csv, json, os, random, re, subprocess, sys, threading, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

DS = os.environ.get("DEEPSEEK_DELEGATE", "deepseek_delegate.py")
MAXCHARS = 150000
B1F = ["family(a1|a2|a3|b|c|d|e)", "input_layers_train_and_test", "target", "target_in_input(y/n/not stated)", "linear_models(list)",
       "nonlinear_models(list)", "kernel_type", "n_samples", "p_features", "tuning_per_class", "linear_baseline_tuned(y/n/not stated)",
       "split_unit(cell|donor|batch|cohort|environment|random|not stated)", "feature_selection_inside_folds(y/n/not stated)",
       "metric_and_unit", "uncertainty_reported(type or none)", "external_or_shifted_test(y/n)", "result_per_class_as_reported",
       "self_benchmark(y/n)", "code_data_availability", "classification_outcome_flag", "other_moderator_reported"]
B2F = ["loop_design", "n_rounds", "experiments_per_round", "initial_design_size", "surrogate_model_family_and_class", "acquisition_rule",
       "per_round_metric", "readout_type", "real_or_simulated", "model_type_comparison(y/n)", "random_or_baseline_control(y/n)",
       "all_rounds_reported(y/n)", "linear_models(list)", "nonlinear_models(list)", "kernel_type"]
B1R = ["same_split", "group_level_split", "feature_selection_inside_folds", "equal_tuning", "tuned_linear_baseline", "target_not_in_input",
       "metric_plus_uncertainty", "n_p_stated", "external_test(low|absent)", "developer_bias"]
B2R = ["random_or_baseline_control", "all_rounds_reported", "initial_design_stated", "real_vs_simulated"]
base = lambda s: s.split("(")[0]
NRM = lambda z: re.sub(r"[^a-z0-9]", "", z.lower())
LOCK = threading.Lock()
STAT = {}


def get(u, tries=3):
    for i in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "LR-bridge/1.0"}), timeout=60).read().decode("utf8", "ignore")
        except Exception:
            time.sleep(2 * (i + 1))
    return ""


def to_text(x):
    x = re.sub(r"<ref-list>.*?</ref-list>", "", x, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x)).strip()


def fetch_fulltext(pm):
    """Returns (text, pmcid, source). Open sources only."""
    j = json.loads(get("https://www.ebi.ac.uk/europepmc/webservices/rest/search?format=json&resultType=lite&query="
                       + urllib.parse.quote(f"EXT_ID:{pm} AND SRC:MED")) or "{}")
    r = (j.get("resultList", {}).get("result") or [{}])[0]
    pmc, doi = r.get("pmcid"), r.get("doi") or ""
    cands = []
    if pmc:
        cands.append(("EPMC", f"https://www.ebi.ac.uk/europepmc/webservices/rest/{pmc}/fullTextXML"))
        cands.append(("PMC_OA", f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pmc&id={pmc}&rettype=xml"))
    if doi.startswith("10.1101"):
        d = json.loads(get(f"https://api.biorxiv.org/details/biorxiv/{doi}") or "{}").get("collection") or []
        if d and d[-1].get("jatsxml"):
            cands.append(("BIORXIV", d[-1]["jatsxml"]))
    for src, u in cands:
        t = to_text(get(u))
        if len(t) >= 3000:
            return t, pmc, src
    return "", pmc, "none"


def prompt(b):
    F, R = (B1F, B1R) if b == "1" else (B2F, B2R)
    return (
        "You extract data from ONE paper (full text in the context file). Use ONLY the full text. Return ONLY one JSON object: "
        '{"fields": {<field>: {"value": "...", "quote": "ONE verbatim sentence from the text, or \\"\\" if the value is \\"not stated\\""}}, '
        '"rob": {<item>: {"rating": "low|high|unclear", "quote": "ONE verbatim sentence"}}}. '
        "Write \"not stated\" as the value when the paper does not say; never guess. Every value that is not \"not stated\" needs a quote. "
        "QUOTE RULE: each quote is a SINGLE sentence copied character for character from the text; no ellipses, no concatenation of sentences, "
        "no paraphrase; if one sentence cannot support the value, pick the most informative single sentence. "
        "Fields: " + "; ".join(F) + ". Risk-of-bias items (low risk if met, high if violated, unclear if not stated): " + "; ".join(R) + ". "
        "Rules: metric = the authors' stated primary metric, else first in abstract, else first in main results table; compare the best model "
        "of each class as reported by the authors on that metric; split = most stringent group-level held-out split reported. "
        "CLASS LABELS: linear = linear in the features: GBLUP, Bayesian alphabet (BayesA/B/C/Cpi, Bayesian LASSO), ridge, lasso, elastic net, "
        "PLS, linear SVM, linear/logistic regression. Non-linear = random forest, gradient boosting (XGBoost/LightGBM), kernels with a "
        "non-linear kernel, RKHS (non-linear unless the kernel is linear), neural nets, trees. Record the kernel type (linear, Gaussian/RBF, "
        "polynomial, other, or none) in kernel_type. "
        "FEATURE SELECTION LEAKAGE: unsupervised filtering or imputation that does not use the labels (variance, MAF, missingness filters, "
        "genotype imputation) is NOT feature-selection leakage; rate feature_selection_inside_folds high only if label-dependent selection, "
        "scaling or tuning used data outside the training folds. "
        "EXTERNAL TEST: external_or_shifted_test = y only for a separate cohort/dataset/study/site/time period not used for training; a "
        "held-out split or cross-validation fold of the same data is NOT external (answer n); external_test RoB is low only if such a separate "
        "set exists, else absent.")


def parse(out):
    body = out.split("[deepseek_usage]")[0]
    u = re.search(r"\[deepseek_usage\] (\{.*\})", out)
    us = json.loads(u.group(1)) if u else {}
    m = re.search(r"\{.*\}", body, re.S)
    try:
        d = json.loads(m.group(0)) if m else None
    except Exception:
        d = None
    return d, us, body


def verify(d, nt):
    ver = {}
    for grp in ("fields", "rob"):
        g = d.get(grp) if isinstance(d, dict) else None
        for k, v in (g if isinstance(g, dict) else {}).items():
            q = v.get("quote", "") if isinstance(v, dict) else ""
            if q:
                ver[f"{grp}.{k}"] = NRM(q) in nt
    return ver


def overall_rob(b, rob):
    rt = lambda k: str((rob.get(k) or {}).get("rating", "unclear")).lower() if isinstance(rob.get(k), dict) else "unclear"
    if b == "1":
        if any(rt(k) == "high" for k in ("same_split", "feature_selection_inside_folds", "target_not_in_input")):
            return "high"
        return "low" if all(rt(k) == "low" for k in B1R[:6]) else "unclear"
    if rt("real_vs_simulated") == "high" or rt("random_or_baseline_control") == "high":
        return "high"
    return "low" if all(rt(k) == "low" for k in B2R) else "unclear"


def call_pro(txtpath, b, timeout, retries):
    out = ""
    for i in range(retries):
        r = subprocess.run(["python3", DS, prompt(b), "-c", txtpath, "--model", "pro", "--temperature", "0", "--max-tokens", "32000",
                            "--timeout", str(timeout)], capture_output=True, text=True)
        out = r.stdout + (("\n" + r.stderr[-300:]) if r.returncode else "")
        d, us, body = parse(out)
        if d:
            return d, us, body
        time.sleep(5 * (i + 1))
    return d, us, body


def work(c, a):
    sid, pm = c
    jp = f"{a.outdir}/{sid}.json"
    if os.path.exists(jp):
        st = json.load(open(jp)).get("status")
        if st in ("READ", "NO_FULLTEXT") or (a.no_retry_failed and st):
            return sid, st + "(cached)"
    t, pmc, src = fetch_fulltext(pm)
    rec = {"sid": sid, "branch": a.branch, "pmid": pm, "pmc": pmc, "fulltext_source": src}
    if not t:
        json.dump({**rec, "status": "NO_FULLTEXT"}, open(jp, "w"))
        return sid, "NO_FULLTEXT"
    rec["text_truncated"] = len(t) > MAXCHARS
    open(f"{a.outdir}/{sid}.txt", "w").write(t[:MAXCHARS])
    d, us, body = call_pro(f"{a.outdir}/{sid}.txt", a.branch, a.timeout, a.retries)
    valid = bool(d and isinstance(d.get("fields"), dict) and d["fields"])
    ver = verify(d, NRM(t[:MAXCHARS])) if valid else {}
    json.dump({**rec, "status": "READ" if valid else "INVALID", "valid": valid, "extraction": d if valid else None, "quotes_verified": ver,
               "usage": us, "raw": None if valid else body[:800]}, open(jp, "w"), indent=1)
    return sid, ("READ quotes ok %d/%d %s" % (sum(ver.values()), len(ver), us)) if valid else "INVALID (empty/bad reply) " + body[:120].replace("\n", " ")


def build_tsv(a):
    F, R = (B1F, B1R) if a.branch == "1" else (B2F, B2R)
    cols = ["sid", "pmid", "pmc", "fulltext_source", "status", "valid", "text_truncated"] + [base(f) for f in F]
    cols += [base(f) + "_quote" for f in F] + ["rob_" + base(r) for r in R] + ["rob_" + base(r) + "_quote" for r in R]
    cols += ["overall_rob", "unverified_quotes", "n_quotes", "n_unverified"]
    rows = []
    for fn in sorted(os.listdir(a.outdir)):
        if not fn.endswith(".json"):
            continue
        j = json.load(open(f"{a.outdir}/{fn}"))
        row = {k: j.get(k, "") for k in ("sid", "pmid", "pmc", "fulltext_source", "status", "text_truncated")}
        row["valid"] = j.get("valid", "")
        e = j.get("extraction") or {}
        for f in F:
            v = (e.get("fields") or {}).get(base(f)) or (e.get("fields") or {}).get(f) or {}
            v = v if isinstance(v, dict) else {"value": v}
            row[base(f)] = v.get("value", ""); row[base(f) + "_quote"] = v.get("quote", "")
        rob = {}
        for r in R:
            v = (e.get("rob") or {}).get(base(r)) or (e.get("rob") or {}).get(r) or {}
            rob[base(r)] = v if isinstance(v, dict) else {"rating": v}
            row["rob_" + base(r)] = rob[base(r)].get("rating", ""); row["rob_" + base(r) + "_quote"] = rob[base(r)].get("quote", "")
        if e:
            row["overall_rob"] = overall_rob(a.branch, rob)
        qv = j.get("quotes_verified") or {}
        bad = [k for k, v in qv.items() if not v]
        row.update(unverified_quotes=";".join(bad), n_quotes=len(qv), n_unverified=len(bad))
        rows.append(row)
    with open(f"{a.outdir}/extraction.tsv", "w", newline="") as fh:
        w = csv.DictWriter(fh, cols, delimiter="\t", extrasaction="ignore")
        w.writeheader(); w.writerows(rows)
    return rows


def read_ids(p):
    out, seen = [], set()
    for ln in open(p):
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        if ln.startswith("{"):
            o = json.loads(ln); pm = str(o["pmid"]); sid = str(o.get("sid") or o.get("id") or pm)
        elif "\t" in ln:
            sid, pm = ln.split("\t")[:2]
        else:
            sid = pm = ln
        if sid not in seen:
            seen.add(sid); out.append((sid, pm.strip()))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pmids", required=True); ap.add_argument("--branch", required=True, choices=["1", "2"])
    ap.add_argument("--outdir", required=True); ap.add_argument("--workers", type=int, default=30)
    ap.add_argument("--limit", type=int, default=None); ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--retries", type=int, default=2); ap.add_argument("--no-retry-failed", action="store_true")
    ap.add_argument("--seed", type=int, default=0, help="seed for shuffling submission order (load balance); output is order-independent")
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    ids = read_ids(a.pmids)
    if a.limit:
        ids = ids[:a.limit]
    random.Random(a.seed).shuffle(ids)
    t0, done, inv = time.time(), 0, 0
    with ThreadPoolExecutor(a.workers) as ex:
        futs = {ex.submit(work, c, a): c for c in ids}
        for f in as_completed(futs):
            done += 1
            try:
                sid, msg = f.result()
            except Exception as e:
                sid, msg = futs[f][0], f"ERROR {type(e).__name__}: {e}"
            inv += msg.startswith("INVALID") or msg.startswith("ERROR")
            el = time.time() - t0
            print(f"[{done}/{len(ids)} {100*done/len(ids):.0f}% el {el:.0f}s eta {el/done*(len(ids)-done):.0f}s] {sid} {msg}", flush=True)
            if done >= 10 and inv / done > 0.3:
                print(f"ALARM: invalid/empty rate {inv}/{done}; check DeepSeek credit/key", flush=True)
    rows = build_tsv(a)
    n = lambda s: sum(r["status"] == s for r in rows)
    print(f"done: total {len(rows)} READ {n('READ')} NO_FULLTEXT {n('NO_FULLTEXT')} INVALID {n('INVALID')} (invalid rate {n('INVALID')/max(1,len(rows)):.1%}); "
          f"quotes unverified {sum(int(r['n_unverified'] or 0) for r in rows)}/{sum(int(r['n_quotes'] or 0) for r in rows)}; tsv {a.outdir}/extraction.tsv")


if __name__ == "__main__":
    main()
