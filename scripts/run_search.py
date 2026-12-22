#!/usr/bin/env python3
"""Logged PubMed search -> candidates.

Usage:
    python3 scripts/run_search.py [--root DIR] [--ids Q01,Q02] [--retmax 200] [--dp 2019:2026]

Reads queries from `<root>/data/search/queries.tsv` (or `<root>/search/queries.tsv` if present)
and writes `<root>/search/search_log.tsv` (every hit count) and `<root>/search/candidates.jsonl`
(new PMIDs only, with abstracts retrieved via NCBI E-utilities).
Optional environment variable: NCBI_API_KEY for higher E-utilities rate limits.
"""
import argparse
import datetime
import glob
import json
import os
import pathlib
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

DEFAULT_ROOT = pathlib.Path(__file__).resolve().parents[1]
E = 'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/'


def get(url, data=None):
    api_key = os.environ.get('NCBI_API_KEY', '').strip()
    if api_key and data is None and 'api_key=' not in url:
        url += ('&' if '?' in url else '?') + 'api_key=' + urllib.parse.quote(api_key)
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=60) as r:
                return r.read()
        except Exception:
            time.sleep(2 + 2 * i)
    raise RuntimeError(url[:100])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default=str(DEFAULT_ROOT), help='Repository or workspace root directory')
    ap.add_argument('--ids', default='', help='Comma-separated query IDs to execute')
    ap.add_argument('--retmax', type=int, default=200)
    ap.add_argument('--dp', default='2019:2026', help='Publication date range (e.g. 2019:2026)')
    a = ap.parse_args()

    root = pathlib.Path(a.root).resolve()
    search_dir = root / 'search'
    search_dir.mkdir(parents=True, exist_ok=True)
    queries_path = search_dir / 'queries.tsv'
    if not queries_path.exists():
        queries_path = root / 'data' / 'search' / 'queries.tsv'

    kb = set(re.findall(
        r'pmid: (\d+)',
        ''.join(open(f, encoding='utf-8').read() for f in glob.glob(str(root / 'reference/literature/papers/*.md')))
    ))
    cand_path = search_dir / 'candidates.jsonl'
    seen = set(json.loads(l)['pmid'] for l in open(cand_path, encoding='utf-8')) if cand_path.exists() else set()
    want = set(a.ids.split(',')) if a.ids else None

    log_path = search_dir / 'search_log.tsv'
    with open(log_path, 'a', encoding='utf-8') as logf, open(cand_path, 'a', encoding='utf-8') as out:
        if logf.tell() == 0:
            logf.write('date\tdatabase\tid\tsection\tquery\tfilters\thits\tretrieved\tin_KB\talready_seen\tnew\n')
        for line in list(open(queries_path, encoding='utf-8'))[1:]:
            qid, sec, q = line.rstrip('\n').split('\t')
            if want and qid not in want:
                continue
            p = urllib.parse.urlencode(dict(
                db='pubmed', retmode='json', retmax=a.retmax, sort='relevance',
                term=q + f' AND {a.dp}[dp]'
            ))
            j = json.loads(get(E + 'esearch.fcgi?' + p))
            ids = j['esearchresult']['idlist']
            cnt = j['esearchresult']['count']
            time.sleep(0.4)
            inkb = [i for i in ids if i in kb]
            dup = [i for i in ids if i in seen and i not in kb]
            new = [i for i in ids if i not in kb and i not in seen]
            for k in range(0, len(new), 100):
                chunk = new[k:k + 100]
                payload = dict(db='pubmed', retmode='xml', id=','.join(chunk))
                api_key = os.environ.get('NCBI_API_KEY', '').strip()
                if api_key:
                    payload['api_key'] = api_key
                x = get(E + 'efetch.fcgi', urllib.parse.urlencode(payload).encode())
                time.sleep(0.4)
                for art in ET.fromstring(x).findall('.//PubmedArticle'):
                    pm = art.findtext('.//PMID')
                    ti = ''.join(art.find('.//ArticleTitle').itertext()) if art.find('.//ArticleTitle') is not None else ''
                    ab = ' '.join(''.join(t.itertext()) for t in art.findall('.//Abstract/AbstractText'))
                    doi = next((e.text for e in art.findall('.//ArticleId') if e.get('IdType') == 'doi'), '')
                    yr = art.findtext('.//JournalIssue/PubDate/Year') or (art.findtext('.//JournalIssue/PubDate/MedlineDate') or '')[:4]
                    out.write(json.dumps(dict(
                        pmid=pm, title=ti, abstract=ab,
                        journal=art.findtext('.//Journal/ISOAbbreviation') or '',
                        year=yr, doi=doi,
                        pubtypes=[t.text for t in art.findall('.//PublicationType')],
                        found_by=qid, section_hint=sec
                    )) + '\n')
            out.flush()
            seen |= set(new)
            logf.write('\t'.join([
                datetime.date.today().isoformat(), 'PubMed', qid, sec, q,
                a.dp + '[dp]; sort=relevance', cnt, str(len(ids)),
                str(len(inkb)), str(len(dup)), str(len(new))
            ]) + '\n')
            logf.flush()
            print(qid, 'hits', cnt, 'retrieved', len(ids), 'inKB', len(inkb), 'dup', len(dup), 'new', len(new), flush=True)


if __name__ == '__main__':
    main()
