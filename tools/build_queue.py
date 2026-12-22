import re,csv,sys
rows={}
for f in sys.argv[1:]:
    for l in open(f):
        if not l.startswith('|'): continue
        c=[x.strip() for x in l.strip().strip('|').split('|')]
        tier=next((x for x in c if x in('MUST','SHOULD')),None)
        if not tier or len(c)<6: continue
        i=c.index(tier); title=c[1]; year=c[2]
        rest=' | '.join(c[i+1:])
        acc=None
        if re.search(r'PMC-OA|PMC\d+',rest): acc='PMC'
        elif re.search(r'preprint-OA|preprint|arXiv|bioRxiv|OA-pub',rest,re.I) and 'closed' not in rest.lower()[:0]: acc='OA'
        if 'closed' in rest.lower() and not acc: acc=None
        pmc=re.search(r'PMC\d{5,}',rest); doi=re.search(r'10\.\d{4,9}/[^\s;,|)\]]+',' | '.join(c))
        key=re.sub(r'\W+','',title.lower())[:50]
        r=dict(tier=tier,title=title[:150],year=year,acc=acc or 'closed',pmc=pmc.group(0) if pmc else '',doi=doi.group(0).rstrip('.') if doi else '',src=f.split('/')[-1][:3])
        if key not in rows or (tier=='MUST' and rows[key]['tier']!='MUST'): rows[key]=r
out=list(rows.values())
with open('reference/literature/reading_queue.tsv','w') as o:
    w=csv.DictWriter(o,fieldnames=list(out[0]),delimiter='\t'); w.writeheader(); w.writerows(out)
from collections import Counter
print(len(out),Counter((r['tier'],r['acc']) for r in out))
