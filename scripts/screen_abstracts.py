#!/usr/bin/env python3
"""Role-tag KB papers with DeepSeek flash from title + Summary/Key findings of each note.
usage: tag_roles.py OUT.jsonl [--n 20] [--seed 1] [--all] [--batch 10]"""
import re, sys, json, random, subprocess, pathlib, argparse, time
ROOT = pathlib.Path(__file__).resolve().parents[1]
CAND = ROOT/'search/candidates.jsonl'
ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--n', type=int, default=20)
ap.add_argument('--seed', type=int, default=1); ap.add_argument('--all', action='store_true'); ap.add_argument('--batch', type=int, default=10)
a = ap.parse_args()
RUBRIC = open(ROOT/'handoff/select/rubric.md').read()
def load(l):
    o=json.loads(l)
    return dict(citekey='pmid'+o['pmid'], title=o['title'], year=o['year'], journal=o['journal'], text=o['abstract'][:2500] or '(NO ABSTRACT)')
lines=[l for l in open(CAND)]
import os
donek=set()
if os.path.exists(a.out): donek={json.loads(x)['citekey'] for x in open(a.out)}
random.Random(a.seed).shuffle(lines)
recs=[r for r in map(load,lines) if r['citekey'] not in donek]
if not a.all: recs=recs[:a.n]
out = open(a.out, 'a')
import concurrent.futures as cf, threading, datetime
lock = threading.Lock(); LOG = open(ROOT/'logs/screen_abstracts.log','a'); t0=time.time(); state={'n':0}
batches=[recs[i:i+a.batch] for i in range(0,len(recs),a.batch)]
def run(bi):
    b=batches[bi]
    ctx = ROOT/f'search/_sb{bi}.txt'
    ctx.write_text('\n\n'.join(f"### {r['citekey']} | {r['year']} | {r['journal']}\nTITLE: {r['title']}\nNOTE: {r['text']}" for r in b))
    task = RUBRIC + "\n\nReturn ONLY a JSON array, one object per paper in the context, keys: citekey, role, section, model_class, task_type, c1, c2, c3, c4, core (yes/no), tier (1, 2 or none), exclude_code, reason (max 20 words), confidence (high/medium/low). Use ONLY the title and abstract given (abstract only, not full text); if the abstract does not say, answer unclear/low. Also add key venue_ok (yes/no: peer-reviewed journal article, not a preprint-only record) and is_review (yes/no). No prose."
    for attempt in range(3):
        r = subprocess.run(['python3', os.environ.get('DEEPSEEK_DELEGATE', 'deepseek_delegate.py'), task, '-c', str(ctx), '--model', 'flash', '--max-tokens', '32000'], capture_output=True, text=True)
        txt=r.stdout; tr=re.search(r'\[deepseek_usage\].*', txt); txt2=txt[:tr.start()] if tr else txt
        m=re.search(r'\[.*\]', txt2, re.S)
        try: arr=json.loads(m.group(0)); break
        except Exception as e: arr=None
    with lock:
        if arr:
            for o in arr: o['usage']=tr.group(0) if tr else ''; out.write(json.dumps(o)+'\n')
            out.flush(); state['n']+=len(b)
        el=time.time()-t0; done=state['n']; tot=len(recs)
        eta=el/max(done,1)*(tot-done)
        LOG.write(f"{datetime.datetime.now():%H:%M:%S} batch {bi+1}/{len(batches)} {'ok' if arr else 'FAILED'} done {done}/{tot} {100*done/tot:.0f}% elapsed {el:.0f}s ETA {eta:.0f}s\n"); LOG.flush()
with cf.ThreadPoolExecutor(16) as ex: list(ex.map(run, range(len(batches))))
LOG.write("FINISHED\n"); LOG.flush()
