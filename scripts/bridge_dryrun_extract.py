"""Dry-run PASS 4/6 (protocol 7, 7A, 10.2): pro extracts + RoB from Europe PMC open full text for shortlisted records.
Usage: python3 -I scripts/bridge_dryrun_extract.py   (candidates below; only open-access full text is used, no paywall access)"""
import json, re, subprocess, time, urllib.request, urllib.parse, os
from concurrent.futures import ThreadPoolExecutor
D = "handoff/bridge/dryrun3/extract"
CAND = [("D086","1","34108982"),("D038","1","42043996"),("d2D028","1","40181452"),("d2D056","1","40949319"),("d2D089","1","30291107"),("D021","2","40291977"),("D054","2","38402403"),("D090","2","42490010"),("D074","2","39713423")]
def get(u):
    for _ in range(3):
        try: return urllib.request.urlopen(u, timeout=60).read().decode("utf8", "ignore")
        except Exception: time.sleep(2)
    return ""
B1F = ["family(a1|a2|a3|b|c|d|e)","input_layers_train_and_test","target","target_in_input(y/n/not stated)","linear_models(list)","nonlinear_models(list)","kernel_type","n_samples","p_features","tuning_per_class","linear_baseline_tuned(y/n/not stated)","split_unit(cell|donor|batch|cohort|environment|random|not stated)","feature_selection_inside_folds(y/n/not stated)","metric_and_unit","uncertainty_reported(type or none)","external_or_shifted_test(y/n)","result_per_class_as_reported","self_benchmark(y/n)","code_data_availability","classification_outcome_flag","other_moderator_reported"]
B2F = ["loop_design","n_rounds","experiments_per_round","initial_design_size","surrogate_model_family_and_class","acquisition_rule","per_round_metric","readout_type","real_or_simulated","model_type_comparison(y/n)","random_or_baseline_control(y/n)","all_rounds_reported(y/n)","linear_models(list)","nonlinear_models(list)"]
B1R = ["same_split","group_level_split","feature_selection_inside_folds","equal_tuning","tuned_linear_baseline","target_not_in_input","metric_plus_uncertainty","n_p_stated","external_test(low|absent)","developer_bias"]
B2R = ["random_or_baseline_control","all_rounds_reported","initial_design_stated","real_vs_simulated"]
NRM = lambda z: re.sub(r"[^a-z0-9]", "", z.lower())
NRM = lambda z: re.sub(r"[^a-z0-9]", "", z.lower())
def prompt(b):
    F, R = (B1F, B1R) if b == "1" else (B2F, B2R)
    return ("You extract data from ONE paper (full text in the context file). Use ONLY the full text. Return ONLY one JSON object: "
      '{"fields": {<field>: {"value": "...", "quote": "verbatim sentence from the text, or \\"\\" if the value is \\"not stated\\""}}, "rob": {<item>: {"rating": "low|high|unclear", "quote": "..."}}}. '
      "Write \"not stated\" as the value when the paper does not say; never guess. Every value that is not \"not stated\" needs a verbatim quote. Fields: " + "; ".join(F) +
      ". Risk-of-bias items (low risk if met, high if violated, unclear if not stated): " + "; ".join(R) +
      ". Rules: metric = the authors' stated primary metric, else first in abstract, else first in main results table; compare the best model of each class as reported by the authors on that metric; split = most stringent group-level held-out split reported. Linear = linear in features (GBLUP/ridge/lasso/elastic net/PLS/linear regression); non-linear = trees, boosting, kernels (non-linear), neural nets.")
def work(c):
    sid, b, pm = c
    if os.path.exists(f"{D}/{sid}.json") and json.load(open(f"{D}/{sid}.json")).get("status") in ("READ", "NO_FULLTEXT"):
        print(sid, "cached", flush=True); return
    if os.path.exists(f"{D}/{sid}.json") and json.load(open(f"{D}/{sid}.json")).get("status") in ("READ", "NO_FULLTEXT"):
        print(sid, "cached", flush=True); return
    j = json.loads(get("https://www.ebi.ac.uk/europepmc/webservices/rest/search?format=json&resultType=lite&query=" + urllib.parse.quote(f"EXT_ID:{pm} AND SRC:MED")) or "{}")
    r = (j.get("resultList", {}).get("result") or [{}])[0]; pmc = r.get("pmcid")
    x = get(f"https://www.ebi.ac.uk/europepmc/webservices/rest/{pmc}/fullTextXML") if pmc else ""
    x = re.sub(r"<ref-list>.*?</ref-list>", "", x, flags=re.S); t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x))
    if len(t) < 3000: print(sid, pm, "NO open full text", pmc, flush=True); json.dump({"sid": sid, "status": "NO_FULLTEXT"}, open(f"{D}/{sid}.json", "w")); return
    open(f"{D}/{sid}.txt", "w").write(t[:150000])
    out = subprocess.run(["python3", os.environ.get("DEEPSEEK_DELEGATE", "deepseek_delegate.py"), prompt(b), "-c", f"{D}/{sid}.txt", "--model", "pro", "--temperature", "0", "--max-tokens", "32000"], capture_output=True, text=True).stdout
    u = re.search(r"\[deepseek_usage\] (\{.*\})", out); body = out.split("[deepseek_usage]")[0]; m = re.search(r"\{.*\}", body, re.S)
    try: d = json.loads(m.group(0))
    except Exception: d = None
    us = json.loads(u.group(1)) if u else {}
    nt = NRM(t)
    ver = {}
    if d:
        for grp in ("fields", "rob"):
            for k, v in (d.get(grp) or {}).items():
                q = (v or {}).get("quote", "") if isinstance(v, dict) else ""
                if q: ver[f"{grp}.{k}"] = NRM(q) in nt
    json.dump({"sid": sid, "branch": b, "pmid": pm, "pmc": pmc, "status": "READ" if d else "BAD_JSON", "extraction": d, "quotes_verified": ver, "usage": us, "raw": None if d else body[:800]}, open(f"{D}/{sid}.json", "w"), indent=1)
    print(sid, b, pm, pmc, "valid" if d else "BAD_JSON", "quotes ok %d/%d" % (sum(ver.values()), len(ver)), us, flush=True)
with ThreadPoolExecutor(8) as ex: list(ex.map(work, CAND))
print('done')
