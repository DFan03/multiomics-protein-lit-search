"""Bridge-search full run, pass-1 pipeline (BRIDGE_PROTOCOL sec 4.2, 6, 8, 10, 14; DEV-5..8).

Subcommands (both resumable, both log to logs/fullrun_<stage>.log):
  retrieve  PubMed, year-sliced esearch (cap 10,000 IDs/query/slice -> month fallback), parallel efetch,
            dedup by PMID with found_by -> <outdir>/records_b{1,2}.jsonl, retrieval_counts.tsv
  screen    DeepSeek flash pass 1, prompt v2 (sha256 a266637b5a0c86d6, checked) -> <outdir>/screen_flash_b{1,2}.jsonl

Branch 1 = Q1.1-Q1.9 + Q1.11, Branch 2 = Q2.1-Q2.7 (all PubMed-searchable strings of sec 4.2; arXiv/OpenAlex
strings Q1.10, Q2.8, Q2.9 are out of scope of this script). Window 2015..run year; Q1.3 (family a3) from 2010 (sec 3.2).
Examples:
  python3 scripts/bridge_fullrun.py retrieve --workers 16
  python3 scripts/bridge_fullrun.py screen --workers 16
  python3 scripts/bridge_fullrun.py retrieve --outdir X --branch 1 --queries Q1.3 --years 2024 --limit 40
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path
from typing import Any, Callable, Iterable, Optional

ROOT = Path(__file__).resolve().parent.parent
BRIDGE = ROOT / "handoff" / "bridge"
QUERY_FILE = BRIDGE / "queries" / "queries_iter5.tsv"
PROMPT_FILE = BRIDGE / "dryrun3" / "prompt_pass1.txt"
SCOPE_FILE = BRIDGE / "dryrun3" / "scope_for_prompts.md"
PROMPT_SHA16 = "a266637b5a0c86d6"
DELEGATE = Path(os.environ.get("DEEPSEEK_DELEGATE", "deepseek_delegate.py"))
COST_FILE = ROOT / "logs" / "bridge_cost.json"
BRANCHES = {
    "1": ["Q1.1", "Q1.2", "Q1.3", "Q1.4", "Q1.5", "Q1.6", "Q1.7", "Q1.8", "Q1.9", "Q1.11"],
    "2": ["Q2.1", "Q2.2", "Q2.3", "Q2.4", "Q2.5", "Q2.6", "Q2.7"],
}
START_YEAR = {"Q1.3": 2010}  # sec 3.2: family a3 from 2010
DEFAULT_START = 2015
RETMAX = 10000
BRANCH_NAME = {"1": "Branch 1 (linear vs non-linear omics prediction)", "2": "Branch 2 (dry-wet loop)"}
STUCK_SECONDS = 120
ESEARCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
EFETCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"


# ----------------------------------------------------------------------------- progress / logging
class Progress:
    """Thread-safe progress logger with ETA and stuck warning (no completion for STUCK_SECONDS)."""

    def __init__(self, stage: str, total: int, log_path: Path, every: float = 10.0) -> None:
        self.stage, self.total, self.every = stage, total, every
        self.done = 0
        self.t0 = self.last_tick = self.last_print = time.time()
        self.lock, self.io = threading.Lock(), threading.Lock()
        self.stop = threading.Event()
        log_path.parent.mkdir(parents=True, exist_ok=True)
        self.fh = open(log_path, "a", buffering=1)
        self.say(f"start total={total}")
        threading.Thread(target=self._watchdog, daemon=True).start()

    def say(self, msg: str) -> None:
        line = f"{time.strftime('%H:%M:%S')} [{self.stage}] {msg}"
        with self.io:
            print(line, flush=True)
            self.fh.write(line + "\n")

    def tick(self, n: int = 1) -> None:
        now = time.time()
        with self.lock:
            self.done += n
            self.last_tick = now
            due = now - self.last_print >= self.every or self.done >= self.total
            if due:
                self.last_print = now
        if due:
            el = now - self.t0
            eta = el / self.done * (self.total - self.done) if self.done else float("nan")
            self.say(f"done={self.done}/{self.total} {100 * self.done / max(self.total, 1):.1f}% "
                     f"elapsed={el:.0f}s eta={eta:.0f}s")

    def _watchdog(self) -> None:
        while not self.stop.wait(15):
            idle = time.time() - self.last_tick
            if idle >= STUCK_SECONDS and self.done < self.total:
                self.say(f"WARNING no record finished for {idle:.0f}s (done={self.done}/{self.total}); possible stall")
                self.last_tick = time.time()  # re-warn every STUCK_SECONDS, not every poll

    def close(self) -> None:
        self.stop.set()
        self.say(f"finished done={self.done}/{self.total} elapsed={time.time() - self.t0:.0f}s")
        self.fh.close()


# ----------------------------------------------------------------------------- pure helpers (tested)
def parse_json_reply(body: str) -> Optional[dict]:
    """Extract the first {...} object from a model reply; None if absent/invalid or not a dict."""
    m = re.search(r"\{.*\}", body.split("[deepseek_usage]")[0], re.S)
    if not m:
        return None
    try:
        j = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    return j if isinstance(j, dict) else None


def parse_usage(out: str) -> Optional[dict]:
    m = re.search(r"\[deepseek_usage\] (\{.*\})", out)
    if not m:
        return None
    try:
        return json.loads(m.group(1))
    except json.JSONDecodeError:
        return None


def read_done_ids(path: Path, key: str = "pmid") -> set[str]:
    """PMIDs already recorded in a jsonl (tolerates a truncated last line)."""
    done: set[str] = set()
    if path.exists():
        for line in path.read_text().splitlines():
            try:
                done.add(str(json.loads(line)[key]))
            except (json.JSONDecodeError, KeyError):
                continue
    return done


def pending(records: Iterable[dict], done: set[str], limit: Optional[int] = None) -> list[dict]:
    todo = [r for r in records if r["pmid"] not in done]
    return todo[:limit] if limit else todo


def load_queries(path: Path = QUERY_FILE) -> dict[str, str]:
    with open(path) as f:
        return {r[0]: r[1] for r in csv.reader(f, delimiter="\t") if len(r) >= 2 and not r[0].startswith("#")}


def parse_pubmed_xml(xml_bytes: bytes) -> list[dict]:
    recs = []
    for a in ET.fromstring(xml_bytes).findall(".//PubmedArticle"):
        title = a.find(".//ArticleTitle")
        ab = " ".join("".join(t.itertext()) for t in a.findall(".//Abstract/AbstractText"))
        recs.append({
            "pmid": a.findtext(".//PMID") or "",
            "title": "".join(title.itertext()) if title is not None else "",
            "abstract": ab,
            "journal": a.findtext(".//Journal/Title") or "",
            "year": a.findtext(".//PubDate/Year") or (a.findtext(".//PubDate/MedlineDate") or "")[:4],
            "doi": next((e.text or "" for e in a.findall(".//ArticleId") if e.get("IdType") == "doi"), ""),
        })
    return recs


def merge_found_by(hits: Iterable[tuple[str, str]]) -> dict[str, list[str]]:
    """(pmid, query) pairs -> {pmid: sorted unique queries}."""
    out: dict[str, set[str]] = {}
    for p, q in hits:
        out.setdefault(p, set()).add(q)
    return {p: sorted(qs) for p, qs in out.items()}


def cost_from_screen(path: Path) -> dict:
    n = valid = prompt = completion = 0
    for line in path.read_text().splitlines() if path.exists() else []:
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        n += 1
        valid += bool(r.get("valid_json"))
        u = r.get("usage") or {}
        prompt += u.get("prompt", 0)
        completion += u.get("completion", 0)
    return {"records": n, "valid_json": valid, "prompt_tokens": prompt, "completion_tokens": completion}


# ----------------------------------------------------------------------------- PubMed access
class RateLimiter:
    """Global request pacing: NCBI allows 3 req/s without an API key, 10 with one."""

    def __init__(self, per_second: float) -> None:
        self.gap, self.lock, self.next = 1.0 / per_second, threading.Lock(), 0.0

    def wait(self) -> None:
        with self.lock:
            now = time.time()
            self.next = max(self.next, now) + self.gap
            delay = self.next - self.gap - now
        if delay > 0:
            time.sleep(delay)


def http_get(url: str, limiter: RateLimiter, tries: int = 4) -> bytes:
    key = os.environ.get("NCBI_API_KEY")
    if key:
        url += "&api_key=" + key
    last: Exception | None = None
    for i in range(tries):
        limiter.wait()
        try:
            return urllib.request.urlopen(url, timeout=60).read()
        except Exception as e:  # network/HTTP 429 etc.
            last = e
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"GET failed after {tries} tries: {url[:100]} ({type(last).__name__})")


def esearch(query: str, mindate: str, maxdate: str, limiter: RateLimiter) -> tuple[int, list[str]]:
    u = (f"{ESEARCH}?db=pubmed&retmode=json&retmax={RETMAX}&datetype=pdat&mindate={mindate}&maxdate={maxdate}"
         f"&term={urllib.parse.quote(query)}")
    d = json.loads(http_get(u, limiter))["esearchresult"]
    return int(d.get("count", 0)), d.get("idlist", [])


def esearch_slice(query: str, year: int, limiter: RateLimiter) -> tuple[int, list[str], str]:
    """One (query, year) slice; if the year exceeds the 10,000 cap, re-slice by month."""
    n, ids = esearch(query, str(year), str(year), limiter)
    if n <= RETMAX:
        return n, ids, "year"
    ids, total = [], 0
    for m in range(1, 13):
        mm = f"{year}/{m:02d}"
        nm, im = esearch(query, mm, mm, limiter)
        if nm > RETMAX:
            raise RuntimeError(f"month slice {mm} exceeds cap ({nm}); needs finer slicing")
        total += nm
        ids += im
    return total, ids, "month"


# ----------------------------------------------------------------------------- retrieve
def cmd_retrieve(a: argparse.Namespace) -> None:
    out = Path(a.outdir)
    out.mkdir(parents=True, exist_ok=True)
    Q = load_queries()
    end_year = a.end_year or date.today().year
    limiter = RateLimiter(10.0 if os.environ.get("NCBI_API_KEY") else 3.0)
    cache_path = out / "esearch_cache.jsonl"  # one line per finished (query, year) slice -> resume
    cache: dict[tuple[str, int], dict] = {}
    if cache_path.exists():
        for line in cache_path.read_text().splitlines():
            try:
                c = json.loads(line)
                cache[(c["query"], c["year"])] = c
            except (json.JSONDecodeError, KeyError):
                continue
    wanted = [q for q in (a.queries.split(",") if a.queries else sum(BRANCHES.values(), [])) if q in Q]
    years = [int(y) for y in a.years.split(",")] if a.years else None
    tasks = []
    for b, qs in BRANCHES.items():
        if a.branch in (b, "both"):
            for q in qs:
                if q in wanted:
                    ys = years or range(START_YEAR.get(q, DEFAULT_START), end_year + 1)
                    tasks += [(b, q, y) for y in ys]
    todo = [t for t in tasks if (t[1], t[2]) not in cache]
    prog = Progress("retrieve-search", len(todo), ROOT / "logs" / "fullrun_retrieve.log")
    lock = threading.Lock()

    def one(t: tuple[str, str, int]) -> None:
        b, q, y = t
        n, ids, how = esearch_slice(Q[q], y, limiter)
        rec = {"branch": b, "query": q, "year": y, "n": n, "ids": ids, "sliced_by": how, "run_date": date.today().isoformat()}
        with lock:
            cache[(q, y)] = rec
            with open(cache_path, "a") as f:
                f.write(json.dumps(rec) + "\n")
        prog.tick()

    run_pool(one, todo, a.workers, prog)
    prog.close()

    for b in BRANCHES:
        if a.branch not in (b, "both"):
            continue
        hits = [(p, t[1]) for t in tasks if t[0] == b for p in cache[(t[1], t[2])]["ids"]]
        found = merge_found_by(hits)
        rec_path = out / f"records_b{b}.jsonl"
        have = read_done_ids(rec_path)
        need = sorted(p for p in found if p not in have)
        if a.limit:
            need = need[:a.limit]
        fprog = Progress(f"retrieve-fetch-b{b}", (len(need) + 99) // 100, ROOT / "logs" / "fullrun_retrieve.log")
        wlock = threading.Lock()

        def fetch(chunk: list[str]) -> None:
            xml = http_get(f"{EFETCH}?db=pubmed&retmode=xml&id={','.join(chunk)}", limiter)
            recs = parse_pubmed_xml(xml)
            with wlock, open(rec_path, "a") as f:
                for r in recs:
                    r["found_by"] = found.get(r["pmid"], [])
                    f.write(json.dumps(r) + "\n")
            fprog.tick()

        run_pool(fetch, [need[i:i + 100] for i in range(0, len(need), 100)], a.workers, fprog)
        fprog.close()
        print(f"branch {b}: unique PMIDs found={len(found)}, records file={len(read_done_ids(rec_path))}", flush=True)

    counts_path = out / "retrieval_counts.tsv"
    with open(counts_path, "w") as f:
        f.write("branch\tquery\tyear\tn\tsliced_by\trun_date\n")
        for (q, y), c in sorted(cache.items()):
            f.write(f"{c['branch']}\t{q}\t{y}\t{c['n']}\t{c['sliced_by']}\t{c['run_date']}\n")
    update_cost("retrieve", {"esearch_slices": len(cache), "outdir": str(out)})


def run_pool(fn: Callable[[Any], None], items: list, workers: int, prog: Progress) -> None:
    """Run fn over items; one failing item is logged, not fatal (rerun resumes it)."""
    with ThreadPoolExecutor(workers) as ex:
        futs = {ex.submit(fn, it): it for it in items}
        for f in as_completed(futs):
            if f.exception():
                prog.say(f"ERROR item failed (will retry on rerun): {f.exception()}")


# ----------------------------------------------------------------------------- screen
def load_prompt() -> str:
    tmpl = PROMPT_FILE.read_text()
    sha = hashlib.sha256(tmpl.encode()).hexdigest()[:16]
    if sha != PROMPT_SHA16:
        sys.exit(f"prompt sha256 {sha} != frozen {PROMPT_SHA16}; refusing to run")
    return tmpl


def screen_one(branch: str, r: dict, tmpl: str, model: str, retries: int = 2) -> dict:
    """Call the delegate; up to 1+retries attempts until valid JSON, then record valid_json=false."""
    task = tmpl.replace("BRANCH_PLACEHOLDER", BRANCH_NAME[branch])
    text = f"PMID {r['pmid']}\nTitle: {r['title']}\nJournal/year: {r['journal']} {r['year']}\nAbstract: {r['abstract'] or '[none]'}\n"
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        f.write(text)
        ctx = f.name
    body, usage, j, attempts = "", None, None, 0
    try:
        for attempts in range(1, retries + 2):
            try:
                p = subprocess.run(["python3", str(DELEGATE), task, "-c", str(SCOPE_FILE), "-c", ctx, "--model", model,
                                    "--temperature", "0", "--max-tokens", "4000"],
                                   capture_output=True, text=True, timeout=300)
                out = p.stdout
            except subprocess.TimeoutExpired:
                out = ""
            usage = parse_usage(out) or usage
            body = out.split("[deepseek_usage]")[0]
            j = parse_json_reply(out)
            if j is not None:
                break
            time.sleep(2 * attempts)
    finally:
        os.unlink(ctx)
    return {"branch": branch, "pmid": r["pmid"], "valid_json": j is not None, "verdict": j,
            "raw": None if j else body[:500], "usage": usage, "attempts": attempts, "model": model}


def cmd_screen(a: argparse.Namespace) -> None:
    out = Path(a.outdir)
    tmpl = load_prompt()
    model = a.model
    tag = "flash" if "flash" in model else "pro"
    for b in BRANCHES:
        if a.branch not in (b, "both"):
            continue
        src, dst = out / f"records_b{b}.jsonl", out / f"screen_{tag}_b{b}.jsonl"
        if not src.exists():
            print(f"branch {b}: {src} missing, run retrieve first", flush=True)
            continue
        records = [json.loads(line) for line in src.read_text().splitlines() if line.strip()]
        todo = pending(records, read_done_ids(dst), a.limit)
        prog = Progress(f"screen-b{b}", len(todo), ROOT / "logs" / "fullrun_screen.log")
        lock = threading.Lock()
        t0 = time.time()

        def work(r: dict) -> None:
            res = screen_one(b, r, tmpl, model)
            with lock, open(dst, "a") as f:
                f.write(json.dumps(res) + "\n")
            prog.tick()

        run_pool(work, todo, a.workers, prog)
        prog.close()
        c = cost_from_screen(dst)
        el = time.time() - t0
        if todo:
            print(f"branch {b}: {len(todo)} new in {el:.0f}s = {el / len(todo):.2f} s/record at {a.workers} workers; "
                  f"valid_json total {c['valid_json']}/{c['records']}", flush=True)
        else:
            print(f"branch {b}: nothing new (already {c['records']} screened)", flush=True)
        update_cost(f"pass1_{tag}_b{b}", c | {"prompt_sha16": PROMPT_SHA16, "model": model, "workers": a.workers})


def update_cost(stage: str, info: dict) -> None:
    """Idempotent per-stage cost log (token counts recomputed from the screen files, so reruns never double count)."""
    COST_FILE.parent.mkdir(parents=True, exist_ok=True)
    cur = json.loads(COST_FILE.read_text()) if COST_FILE.exists() else {}
    cur.setdefault("stages", {})[stage] = info | {"updated": time.strftime("%Y-%m-%d %H:%M:%S")}
    COST_FILE.write_text(json.dumps(cur, indent=2))


# ----------------------------------------------------------------------------- CLI
def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("retrieve", cmd_retrieve), ("screen", cmd_screen)):
        p = sub.add_parser(name)
        p.add_argument("--outdir", default=str(BRIDGE / "full"), help="output directory (default handoff/bridge/full)")
        p.add_argument("--branch", choices=["1", "2", "both"], default="both")
        p.add_argument("--workers", type=int, default=16)
        p.add_argument("--limit", type=int, default=None, help="test only: max records to fetch/screen")
        p.set_defaults(fn=fn)
        if name == "retrieve":
            p.add_argument("--queries", help="comma list, e.g. Q1.3,Q1.4 (test only)")
            p.add_argument("--years", help="comma list, e.g. 2024 (test only)")
            p.add_argument("--end-year", type=int, default=None, help="default: current year")
        else:
            p.add_argument("--model", default="flash", help="pass 1 = flash (DEV-8)")
    return ap


def main(argv: Optional[list[str]] = None) -> None:
    a = build_parser().parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
