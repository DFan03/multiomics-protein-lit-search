import os
import time,json,urllib.request,urllib.parse,concurrent.futures as cf,difflib
rows=[l.rstrip('\n').split('\t') for l in open('search/pdf_request_doi.tsv')]
def full(t): return t
import re
req=[l for l in open('handoff/PDF_REQUEST.md') if l.startswith('| ') and '.pdf' in l]
titles={ [x.strip() for x in l.strip().strip('|').split('|')][2].replace('.pdf',''):[x.strip() for x in l.strip().strip('|').split('|')][0] for l in req}
def go(k):
    t=titles[k].replace('(title unverified)','').strip()
    u='https://api.crossref.org/works?rows=3&select=DOI,title,issued,container-title&query.bibliographic='+urllib.parse.quote(t)
    time.sleep(0.6)
    try:
        d=json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent': f"LR-review (mailto:{os.environ.get('CONTACT_EMAIL', 'research@example.org')})"}),timeout=30))['message']['items']
        best=max(d,key=lambda i:difflib.SequenceMatcher(None,t.lower(),(i.get('title') or [''])[0].lower()).ratio())
        r=difflib.SequenceMatcher(None,t.lower(),(best.get('title') or [''])[0].lower()).ratio()
        return k,best['DOI'],round(r,2),(best.get('container-title') or [''])[0],t[:60]
    except Exception as e: return k,'',0,str(e)[:30],t[:60]
with cf.ThreadPoolExecutor(2) as ex: res=list(ex.map(go,titles))
open('search/pdf_request_doi.tsv','w').write('\n'.join('\t'.join(map(str,r)) for r in res))
print(sum(1 for r in res if r[2]>=0.9),'confident of',len(res))
