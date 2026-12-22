#!/usr/bin/env python3
"""Full-text verification of candidates via Europe PMC OA XML + DeepSeek flash. usage: read_fulltext.py QUEUE.tsv OUT.jsonl [--n N]"""
import os
import sys,re,json,urllib.request,urllib.parse,subprocess,pathlib,concurrent.futures as cf,threading,time,datetime,argparse
R = pathlib.Path(__file__).resolve().parents[1]; ap=argparse.ArgumentParser(); ap.add_argument('q'); ap.add_argument('out'); ap.add_argument('--n',type=int,default=0); a=ap.parse_args()
rows=[l.rstrip('\n').split('\t') for l in open(a.q)][1:]
if a.n: rows=rows[:a.n]
(R/'search/ft').mkdir(exist_ok=True)
def get(u):
    for i in range(3):
        try: return urllib.request.urlopen(u,timeout=60).read().decode('utf8','ignore')
        except Exception: time.sleep(2)
    return ''
def fulltext(pmid):
    mk=R/f'search/ft/{pmid}.preprint'
    if mk.exists() and (R/f'search/ft/{pmid}.txt').exists(): return (R/f'search/ft/{pmid}.txt').read_text(),'PREPRINT:'+mk.read_text().split('\t')[0]
    j=json.loads(get('https://www.ebi.ac.uk/europepmc/webservices/rest/search?format=json&resultType=lite&query='+urllib.parse.quote(f'EXT_ID:{pmid} AND SRC:MED')) or '{}')
    r=(j.get('resultList',{}).get('result') or [{}])[0]; pmc=r.get('pmcid')
    if not pmc: return None,pmc
    x=get(f'https://www.ebi.ac.uk/europepmc/webservices/rest/{pmc}/fullTextXML')
    if len(x)<3000: x=get('https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pmc&retmode=xml&id='+pmc.replace('PMC',''))
    x=re.sub(r'<ref-list>.*?</ref-list>','',x,flags=re.S); t=re.sub(r'<[^>]+>',' ',x); t=re.sub(r'\s+',' ',t)
    return (t if len(t)>3000 else None),pmc
Q='''You verify ONE paper against strict rules for a literature review. Use ONLY the full text given. Rules: C1 at least TWO measured omics layers as model inputs (tier-2 minimal case: a single RNA layer -> protein); C2 the predicted target is a protein-level measurement (MS proteomics, CITE-seq/ADT surface protein, recombinant expression/titer); C3 at least one linear/classical model (PCA, CCA/PLS, MOFA, elastic net, linear regression, Seurat-style linear) AND at least one non-linear model (autoencoder/VAE, MLP, trees, kernels, GNN, foundation model) are evaluated on the same data and split, or the paper is a review/benchmark reporting such comparisons; C4 held-out evaluation. Return ONLY one JSON object with keys: c1,c2,c3,c4 (yes/no), core (yes/no), tier (1/2/none), paper_type (primary/review/benchmark/other), layers_in (list), protein_out (string), linear_models (list), nonlinear_models (list), split (string), n_samples (string), metric (string), result (string: who wins, with numbers), verdict (nonlinear_better/linear_better/tie/mixed/not_compared), quotes (object: key c1,c2,c3,c4,result -> EXACT verbatim sentence copied from the text, max 40 words), caveats (string). Quotes must be copied character for character; if you cannot find one use "".'''
lock=threading.Lock(); out=open(a.out,'a'); log=open(R/'logs/read_fulltext.log','a'); st={'n':0}; t0=time.time()
def work(r):
    src,pmid,key=r; res=dict(key=key,pmid=pmid,src=src)
    try:
        txt,pmc=fulltext(pmid) if pmid else (None,None); res['pmc']=pmc
        if not txt: res['status']='NO_FULLTEXT'
        else:
            f=R/f'search/ft/{pmid}.txt'; f.write_text(txt)
            ctx=R/f'search/ft/{pmid}.ctx'; ctx.write_text(txt[:150000])
            p=subprocess.run(['python3',os.environ.get('DEEPSEEK_DELEGATE', 'deepseek_delegate.py'),Q,'-c',str(ctx),'--model','flash','--max-tokens','32000'],capture_output=True,text=True)
            o=p.stdout; tr=re.search(r'\[deepseek_usage\].*',o); o2=o[:tr.start()] if tr else o
            m=re.search(r'\{.*\}',o2,re.S); d=json.loads(m.group(0)); res.update(d); res['usage']=tr.group(0) if tr else ''
            nt=re.sub(r'\s+',' ',txt).lower(); res['quotes_verified']={k:(bool(v) and re.sub(r'\s+',' ',v).lower().strip(' .') in nt) for k,v in (d.get('quotes') or {}).items()}
            res['status']='READ'; res['version']='preprint' if str(pmc).startswith('PREPRINT') else 'published'
    except Exception as e: res['status']='ERROR '+str(e)[:80]
    with lock:
        out.write(json.dumps(res)+'\n'); out.flush(); st['n']+=1; el=time.time()-t0
        log.write(f"{datetime.datetime.now():%H:%M:%S} {st['n']}/{len(rows)} {key} {res['status']} elapsed {el:.0f}s ETA {el/st['n']*(len(rows)-st['n']):.0f}s\n"); log.flush()
with cf.ThreadPoolExecutor(16) as ex: list(ex.map(work,rows))
log.write('FINISHED\n'); log.flush()
