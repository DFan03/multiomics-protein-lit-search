"""Tag protein-target candidate records by data type / model class / datasets from title+abstract.
usage: replan_tag.py OUT.jsonl [--n N] [--workers W] [--batch B]   (resumable; secondary LLM via SCREENING_API_CMD)"""
import json,sys,os,subprocess,argparse,re,threading,time
from concurrent.futures import ThreadPoolExecutor
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ap=argparse.ArgumentParser();ap.add_argument('out');ap.add_argument('--n',type=int,default=0);ap.add_argument('--workers',type=int,default=8);ap.add_argument('--batch',type=int,default=8);ap.add_argument('--model',default=os.environ.get('SCREENING_MODEL','default'));ap.add_argument('--cand2',action='store_true')
a=ap.parse_args()
scr=[json.loads(l) for l in open(ROOT+'/search/screened.jsonl')]
cand={}
for l in open(ROOT+'/search/candidates.jsonl'):
    d=json.loads(l); cand['pmid'+str(d['pmid'])]=d
P=[r for r in scr if r['c2'] in('yes','unclear') and r['is_review']!='yes' and r['model_class']!='review']
if a.cand2:
    cand={}
    for l in open(ROOT+'/search2/candidates2.jsonl'):
        d=json.loads(l); cand['pmid'+str(d['pmid'])]=d
    P=[{'citekey':k} for k in cand if cand[k]['abstract']]
if a.n: P=P[:a.n]
done=set()
if os.path.exists(a.out): done={json.loads(x)['citekey'] for x in open(a.out)}
P=[r for r in P if r['citekey'] not in done and r['citekey'] in cand]
SYS="""You tag papers for a literature review on predicting PROTEIN levels from other omics (RNA etc.) with linear vs non-linear models. Use ONLY title+abstract. Never guess: use "not_stated".
Return a JSON list, one object per paper, same order, keys:
citekey; data_type: bulk|single_cell|both|other|not_stated (single_cell includes CITE-seq/ADT, scRNA-seq; bulk includes tissue/tumour/cell-line proteomics, cell culture titer);
input_layers (list e.g. ["RNA","ATAC"]); target (what is predicted, e.g. "ADT surface protein","MS protein abundance","titer"); target_is_protein_abundance: yes|no|unclear (no = e.g. protein structure/function/fitness, drug response);
linear_methods (named, list); nonlinear_methods (named, list); head_to_head_in_paper: yes|no|unclear (a linear and a non-linear model compared on same data in this paper);
datasets (named public datasets or cohorts, list); split_reported (e.g. "random CV","held-out donor","external cohort","not_stated"); metric_reported (e.g. "per-protein Pearson","per-cell Pearson","RMSE","not_stated");
paper_type: method|benchmark|application|other. JSON only."""
lock=threading.Lock();f=open(a.out,'a');t0=time.time();n=[0]
def run(b):
    items=[{'citekey':r['citekey'],'title':cand[r['citekey']].get('title',''),'abstract':cand[r['citekey']].get('abstract','')} for r in b]
    p=subprocess.run(['python3',os.environ.get('SCREENING_API_CMD', 'screening_api.py'),json.dumps(items),'--model',a.model,'--max-tokens','16000','--system',SYS],capture_output=True,text=True)
    out=p.stdout; m=re.search(r'\[.*\]',re.split(r'\[(?:usage|llm_usage|deepseek_usage)\]',out)[0],re.S)
    try: res=json.loads(m.group(0))
    except Exception: 
        with lock: open(ROOT+'/logs/replan_tag.err','a').write(out[:500]+'\n'); return
    u=re.search(r'\[(?:usage|llm_usage|deepseek_usage)\] (.*)',out); 
    with lock:
        for r in res: f.write(json.dumps(r)+'\n')
        f.flush(); n[0]+=len(res); print(f'{n[0]}/{len(P)} {time.time()-t0:.0f}s',flush=True)
B=[P[i:i+a.batch] for i in range(0,len(P),a.batch)]
with ThreadPoolExecutor(a.workers) as ex: list(ex.map(run,B))
