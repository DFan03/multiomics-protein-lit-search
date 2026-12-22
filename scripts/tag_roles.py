#!/usr/bin/env python3
"""Role-tag KB papers with DeepSeek flash from title + Summary/Key findings of each note.
usage: tag_roles.py OUT.jsonl [--n 20] [--seed 1] [--all] [--batch 10]"""
import os
import re, sys, json, random, subprocess, pathlib, argparse, time
ROOT = pathlib.Path(__file__).resolve().parents[1]
P = ROOT/'reference/literature/papers'
ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('--n', type=int, default=20)
ap.add_argument('--seed', type=int, default=1); ap.add_argument('--all', action='store_true'); ap.add_argument('--batch', type=int, default=10)
a = ap.parse_args()
RUBRIC = open(ROOT/'handoff/select/rubric.md').read()
def load(f):
    t = f.read_text(); fm = {}
    m = re.match(r'---\n(.*?)\n---\n(.*)', t, re.S)
    for l in m.group(1).splitlines():
        if ':' in l: k, v = l.split(':', 1); fm[k.strip()] = v.strip()
    body = m.group(2)
    s = re.search(r'## Summary\n(.*?)(?=\n## )', body, re.S); k = re.search(r'## Key findings\n(.*?)(?=\n## )', body, re.S)
    return dict(citekey=fm.get('citekey', f.stem), title=fm.get('title',''), year=fm.get('year',''), journal=fm.get('journal',''),
                text=((s.group(1).strip() if s else '') + '\n' + (k.group(1).strip() if k else ''))[:1800])
files = sorted(P.glob('*.md')); random.Random(a.seed).shuffle(files)
if not a.all: files = files[:a.n]
recs = [load(f) for f in files]
out = open(a.out, 'a')
import concurrent.futures as cf, threading, datetime
lock = threading.Lock(); LOG = open(ROOT/'logs/tag_roles.log','a'); t0=time.time(); state={'n':0}
batches=[recs[i:i+a.batch] for i in range(0,len(recs),a.batch)]
def run(bi):
    b=batches[bi]
    ctx = ROOT/f'handoff/select/_batch{bi}.txt'
    ctx.write_text('\n\n'.join(f"### {r['citekey']} | {r['year']} | {r['journal']}\nTITLE: {r['title']}\nNOTE: {r['text']}" for r in b))
    task = RUBRIC + "\n\nReturn ONLY a JSON array, one object per paper in the context, keys: citekey, role, section, model_class, task_type, c1, c2, c3, c4, core (yes/no), tier (1, 2 or none), exclude_code, reason (max 20 words), confidence (high/medium/low). Use ONLY the information given; if the note does not say, answer unclear/low. No prose."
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
with cf.ThreadPoolExecutor(8) as ex: list(ex.map(run, range(len(batches))))
LOG.write("FINISHED\n"); LOG.flush()
