"""Dry-run screening (protocol sec 10.1). DO NOT RUN before the user approves the dry run.
Usage: python3 scripts/bridge_dryrun_run.py flash|pro   -> handoff/bridge/dryrun/screen_{model}_b{1,2}.jsonl + cost line
Pro is blind to flash (separate invocation, no shared inputs). Per-record calls so JSON validity (PASS 1) is measurable."""
import json, sys, subprocess, tempfile, os, re, hashlib, os.path as P
from concurrent.futures import ThreadPoolExecutor
model = sys.argv[1]; assert model in ("flash", "pro")
D = os.environ.get("DRY_DIR", "handoff/bridge/dryrun"); tmpl = open(f"{D}/prompt_pass1.txt").read()
print("prompt sha256", hashlib.sha256(tmpl.encode()).hexdigest()[:16], "model", model, flush=True)
def one(args):
    b, r = args
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        f.write(f"PMID {r['pmid']}\nTitle: {r['title']}\nJournal/year: {r['journal']} {r['year']}\nAbstract: {r['abstract'] or '[none]'}\n")
    task = tmpl.replace("BRANCH_PLACEHOLDER", "Branch 1 (linear vs non-linear omics prediction)" if b == "1" else "Branch 2 (dry-wet loop)")
    out = subprocess.run(["python3", os.environ.get("DEEPSEEK_DELEGATE", "deepseek_delegate.py"), task, "-c", f"{D}/scope_for_prompts.md", "-c", f.name,
                          "--model", model, "--temperature", "0", "--max-tokens", "4000" if model == "flash" else "16000"], capture_output=True, text=True).stdout
    os.unlink(f.name)
    u = re.search(r"\[deepseek_usage\] (\{.*\})", out); body = out.split("[deepseek_usage]")[0]
    m = re.search(r"\{.*\}", body, re.S)
    try: j = json.loads(m.group(0)) if m else None
    except Exception: j = None
    return {"branch": b, "pmid": r["pmid"], "valid_json": j is not None, "verdict": j, "raw": None if j else body[:500], "usage": json.loads(u.group(1)) if u else None}
for b in "12":
    R = [json.loads(l) for l in open(f"{D}/records_b{b}.jsonl")]
    with ThreadPoolExecutor(8) as ex: res = list(ex.map(one, [(b, r) for r in R]))
    with open(f"{D}/screen_{model}_b{b}.jsonl", "w") as f:
        for x in res: f.write(json.dumps(x) + "\n")
    print("branch", b, "valid", sum(x["valid_json"] for x in res), "/", len(res), flush=True)
