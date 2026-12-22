#!/usr/bin/env python3
"""For NO_FULLTEXT rows: find preprint (Europe PMC SRC:PPR, bioRxiv/medRxiv DOI, arXiv), save text to search/ft/<pmid>.txt + .preprint marker.
usage: find_preprints.py FT.jsonl OUT.tsv"""
import sys,re,json,urllib.request,urllib.parse,difflib,pathlib,time,io
R = pathlib.Path(__file__).resolve().parents[1]; ft=[json.loads(l) for l in open(sys.argv[1])]; out=open(sys.argv[2],'w')
out.write('key\tpmid\tstatus\tpreprint_id\tserver\tsimilarity\tpublished_title\tpreprint_title\n')
def get(u,raw=False):
    for i in range(3):
        try:
            b=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0 (research script)'}),timeout=60).read()
            return b if raw else b.decode('utf8','ignore')
        except Exception: time.sleep(2)
    return b'' if raw else ''
cand={}
for l in open(R/'search/candidates.jsonl'):
    o=json.loads(l); cand[o['pmid']]=o
def title_of(pmid,key):
    if pmid in cand: return cand[pmid]['title']
    f=R/f'reference/literature/papers/{key}.md'
    if f.exists():
        m=re.search(r'title: (.*)',f.read_text()); return m.group(1) if m else ''
    return ''
def norm(s): return re.sub(r'[^a-z0-9 ]','',s.lower())
def pdf_text(b):
    try:
        import pypdf; r=pypdf.PdfReader(io.BytesIO(b)); return re.sub(r'\s+',' ',' '.join(p.extract_text() or '' for p in r.pages))
    except Exception: return ''
for o in ft:
    if o.get('status')!='NO_FULLTEXT': continue
    pmid,key=o['pmid'],o['key']; ti=title_of(pmid,key)
    if not ti: out.write(f'{key}\t{pmid}\tno_title\t\t\t\t\t\n'); continue
    q=urllib.parse.quote(f'TITLE:"{ti[:200]}" AND SRC:PPR'); j=json.loads(get(f'https://www.ebi.ac.uk/europepmc/webservices/rest/search?format=json&resultType=lite&pageSize=5&query={q}') or '{}')
    best=None
    for r in j.get('resultList',{}).get('result',[]):
        s=difflib.SequenceMatcher(None,norm(ti),norm(r.get('title',''))).ratio()
        if not best or s>best[0]: best=(s,r)
    if not best or best[0]<0.85: out.write(f'{key}\t{pmid}\tno_preprint_found\t\t\t{best[0] if best else 0:.2f}\t{ti[:70]}\t\n'); out.flush(); continue
    s,r=best; doi=r.get('doi',''); pid=r.get('id'); txt=''; server=(r.get('bookOrReportDetails') or {}).get('publisher','') or r.get('journalTitle','') or ''
    if r.get('pmcid'): txt=re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',get(f'https://www.ebi.ac.uk/europepmc/webservices/rest/{r["pmcid"]}/fullTextXML')))
    if len(txt)<3000 and doi.startswith('10.1101/'): txt=pdf_text(get(f'https://www.biorxiv.org/content/{doi}v1.full.pdf',raw=True)) or pdf_text(get(f'https://www.medrxiv.org/content/{doi}v1.full.pdf',raw=True))
    if len(txt)<3000 and 'arxiv' in (doi+server).lower(): pass
    if len(txt)>=3000:
        (R/f'search/ft/{pmid}.txt').write_text(txt); (R/f'search/ft/{pmid}.preprint').write_text(f'{pid}\t{doi}\t{server}')
        out.write(f'{key}\t{pmid}\tpreprint_text_saved\t{doi or pid}\t{server}\t{s:.2f}\t{ti[:70]}\t{r.get("title","")[:70]}\n')
    else: out.write(f'{key}\t{pmid}\tpreprint_found_no_text\t{doi or pid}\t{server}\t{s:.2f}\t{ti[:70]}\t{r.get("title","")[:70]}\n')
    out.flush()
