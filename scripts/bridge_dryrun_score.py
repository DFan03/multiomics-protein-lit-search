import json,csv,collections,sys
D=sys.argv[1]
K={r["sid"]:r for r in csv.DictReader(open(f"{D}/human_sheet_key.tsv"),delimiter="\t")}
ref={r[0]:r[1] for r in csv.reader(open(f"{D}/ref.tsv"),delimiter="\t")}
def load(m):
    d={}
    for b in "12":
        for l in open(f"{D}/screen_{m}_b{b}.jsonl"):
            x=json.loads(l); d[(b,x["pmid"])]=(x["verdict"] or {}).get("tier","bad")
    return d
inc=lambda t:t in("core","supporting")
def kappa(a,b):
    n=len(a);po=sum(x==y for x,y in zip(a,b))/n;pa=sum(a)/n;pb=sum(b)/n;pe=pa*pb+(1-pa)*(1-pb);return (po-pe)/(1-pe)
print("ref tiers",collections.Counter(ref.values()),{b:dict(collections.Counter(ref[s] for s,k in K.items() if k["branch"]==b)) for b in "12"})
for name in("flash","pro"):
    M=load(name);h=[inc(ref[s]) for s in K];m=[inc(M[(k["branch"],k["pmid"])]) for k in K.values()]
    tp=sum(a and b for a,b in zip(h,m));lost=[(s,ref[s],M[(k["branch"],k["pmid"])]) for s,k in K.items() if ref[s]=="core" and M[(k["branch"],k["pmid"])] in("exclude","context")]
    missed=[(s,ref[s],M[(k["branch"],k["pmid"])]) for s,k in K.items() if inc(ref[s]) and not inc(M[(k["branch"],k["pmid"])])]
    print(name,"sens",f"{tp}/{sum(h)}","kappa(include vs not)",round(kappa(h,m),3),"core lost:",lost,"include missed:",missed,collections.Counter(M.values()))
for b in "12": print("branch",b,"ref includes",sum(inc(ref[s]) for s,k in K.items() if k["branch"]==b))
