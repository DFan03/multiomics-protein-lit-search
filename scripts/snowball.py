#!/usr/bin/env python3
"""Citation snowball via Europe PMC from seed PMIDs. Adds new PMIDs (with abstracts) to search/candidates.jsonl. usage: snowball.py seeds.txt"""
import sys,json,re,time,urllib.request,datetime,pathlib,collections,concurrent.futures as cf
import xml.etree.ElementTree as ET, urllib.parse
R = pathlib.Path(__file__).resolve().parents[1]; S=R/'search'
seeds=[x.strip() for x in open(sys.argv[1]) if x.strip()]
def get(u,data=None):
    for i in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(u,data=data),timeout=60).read()
        except Exception: time.sleep(2+2*i)
    return b'{}'
def links(pm):
    res={'ref':[], 'cit':[]}
    for kind,path in(('ref','references'),('cit','citations')):
        page=1
        while page<=6:
            j=json.loads(get(f'https://www.ebi.ac.uk/europepmc/webservices/rest/MED/{pm}/{path}?format=json&pageSize=1000&page={page}') or '{}')
            L=j.get('referenceList',{}).get('reference') or j.get('citationList',{}).get('citation') or []
            res[kind]+=[x['id'] for x in L if x.get('source')=='MED' and x.get('id')]
            if len(L)<1000: break
            page+=1
    return pm,res
with cf.ThreadPoolExecutor(8) as ex: out=list(ex.map(links,seeds))
kb=set(re.findall(r'pmid: (\d+)',''.join(p.read_text() for p in (R/'reference/literature/papers').glob('*.md'))))
seen={json.loads(l)['pmid'] for l in open(S/'candidates.jsonl')}
cnt=collections.Counter(); who=collections.defaultdict(set)
for pm,r in out:
    for k in('ref','cit'):
        for i in set(r[k]): cnt[i]+=1; who[i].add(pm)
    print(pm,'refs',len(r['ref']),'cits',len(r['cit']),flush=True)
new=[i for i in cnt if i not in kb and i not in seen]
print('linked',len(cnt),'new',len(new),'linked>=2 seeds',sum(1 for i in new if cnt[i]>=2))
# fetch abstracts for all new (time over cost)
lg=open(S/'search_log.tsv','a'); fo=open(S/'candidates.jsonl','a'); got=0
def fetch(ch):
    x=get('https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi',urllib.parse.urlencode(dict(db='pubmed',retmode='xml',id=','.join(ch))).encode()); time.sleep(0.3)
    try: return ET.fromstring(x).findall('.//PubmedArticle')
    except Exception: return []
chunks=[new[k:k+100] for k in range(0,len(new),100)]
with cf.ThreadPoolExecutor(3) as ex:
    for arts in ex.map(fetch,chunks):
        for art in arts:
            pm=art.findtext('.//PMID'); ti=''.join(art.find('.//ArticleTitle').itertext()) if art.find('.//ArticleTitle') is not None else ''
            ab=' '.join(''.join(t.itertext()) for t in art.findall('.//Abstract/AbstractText'))
            doi=next((e.text for e in art.findall('.//ArticleId') if e.get('IdType')=='doi'),'')
            yr=art.findtext('.//JournalIssue/PubDate/Year') or (art.findtext('.//JournalIssue/PubDate/MedlineDate') or '')[:4]
            fo.write(json.dumps(dict(pmid=pm,title=ti,abstract=ab,journal=art.findtext('.//Journal/ISOAbbreviation') or '',year=yr,doi=doi,pubtypes=[t.text for t in art.findall('.//PublicationType')],found_by='snow:%d'%cnt[pm],section_hint='snow'))+'\n'); got+=1
fo.flush()
lg.write('\t'.join([datetime.date.today().isoformat(),'EuropePMC','snowball','-','citation snowball from %d seeds'%len(seeds),'refs+citations',str(len(cnt)),str(len(cnt)),'-','-',str(got)])+'\n')
print('added',got)
