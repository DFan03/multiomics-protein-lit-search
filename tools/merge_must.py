import re,sys,csv
rows=[]
for f in sys.argv[1:]:
    src=f.split('/')[-1][:3]
    for l in open(f):
        if not l.startswith('|'): continue
        c=[x.strip() for x in l.strip().strip('|').split('|')]
        if len(c)<7 or not any(x=='MUST' for x in c): continue
        i=c.index('MUST')
        title,year=c[1],c[2]
        acc=next((x for x in c[i+1:] if re.match(r'(PMC-OA|closed|preprint|OA-pub)',x)),'?')
        cls='open' if re.match(r'(PMC-OA|preprint|OA-pub)',acc) else ('closed' if acc.startswith('closed') else '?')
        why=c[i+1]
        rows.append((src,title,year,cls,acc,why))
with open('reference/literature/MUST_MERGED.tsv','w') as o:
    w=csv.writer(o,delimiter='\t'); w.writerow(['src','title','year','class','access','why']); w.writerows(rows)
from collections import Counter
print(len(rows),Counter(r[3] for r in rows))
