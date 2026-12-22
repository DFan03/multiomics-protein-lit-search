#!/usr/bin/env python3
"""Build a citation pool from downloaded full texts (JATS XML and PDF).

Run from the project root (not from inside the pdfs folder):
    python3 -I tools/citation_pool.py <file.xml|file.pdf> ... [--out-dir reference/literature]

Outputs in --out-dir:
    citation_pool.tsv     every cited work, sorted by n_sources (desc)
    MUST_READ_pool.tsv    rows with n_sources >= 3

Method limits (best effort):
    * JATS XML: <ref> entries are read with xml.etree; DOI from pub-id (fallback:
      ext-link doi, then a DOI regex over the citation text); title from article-title.
    * PDF: text from pdftotext -layout if installed, else pypdf layout mode. Only the
      text after the LAST 'References' heading is used; DOIs are regex-matched and a
      year is taken from the text chunk preceding each DOI. PDF references without a
      DOI are not pooled, and PDF rows have no title (titles need a Crossref lookup).
    * Source papers are excluded from the pool (their own DOI / title).
    * External entities/DTD declarations in XML are refused; nothing is fetched from the network.
"""
from __future__ import annotations

import argparse
import csv
import re
import shutil
import subprocess
import sys
import unicodedata
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

DOI_RE = re.compile(r'10\.\d{4,9}/[^\s"<>]+')
YEAR_RE = re.compile(r'(?<!\d)(19[5-9]\d|20[0-3]\d)(?!\d)')
REF_HEADING_RE = re.compile(
    r'^[ \t]*(?:\d+[ \t]+)?(references|bibliography|literature cited)[ \t]*(?:\d+)?[ \t]*:?[ \t]*$',
    re.I | re.M)
INLINE_REF_HEADING_RE = re.compile(r'(?<![A-Za-z])References(?![A-Za-z])')  # 2-column fallback
CITATION_TAGS = ('mixed-citation', 'element-citation', 'nlm-citation')
MIN_TITLE_KEY = 20          # shortest normalised title used as a dedup key
MUST_READ_MIN = 3
OUT_FIELDS = ['doi', 'title', 'year', 'n_sources', 'sources']


@dataclass
class Ref:
    doi: str = ''
    title: str = ''
    year: str = ''
    first_author: str = ''


@dataclass
class SourceResult:
    stem: str
    path: str
    status: str = 'error'          # ok | empty | error
    note: str = ''
    refs: list = field(default_factory=list)
    self_dois: set = field(default_factory=set)
    self_titles: set = field(default_factory=set)


# ---------- normalisation helpers ----------

def local(tag) -> str:
    return tag.rsplit('}', 1)[-1] if isinstance(tag, str) else ''


def clean(el) -> str:
    return ' '.join(''.join(el.itertext()).split())


def norm_doi(raw: str) -> str:
    if not raw:
        return ''
    s = raw.strip()
    s = re.sub(r'^(?:https?://)?(?:dx\.)?doi\.org/', '', s, flags=re.I)
    s = re.sub(r'^doi:\s*', '', s, flags=re.I).lower()
    while s:
        if s[-1] in '.,;:\'"]>':
            s = s[:-1]
        elif s[-1] == ')' and s.count(')') > s.count('('):
            s = s[:-1]
        else:
            break
    return s if re.fullmatch(r'10\.\d{4,9}/\S+', s) else ''


def norm_title(s: str) -> str:
    s = unicodedata.normalize('NFKD', s or '')
    s = ''.join(c for c in s if not unicodedata.combining(c)).lower()
    return ' '.join(re.findall(r'[^\W_]+', s))


# ---------- JATS XML ----------

def _find_all(el, name):
    return [d for d in el.iter() if local(d.tag) == name]


def _find_first(el, name):
    for d in el.iter():
        if local(d.tag) == name:
            return d
    return None


def _doi_from_pub_ids(el) -> str:
    for d in _find_all(el, 'pub-id'):
        if (d.get('pub-id-type') or '').lower() == 'doi':
            n = norm_doi(clean(d))
            if n:
                return n
    for d in _find_all(el, 'ext-link'):
        if (d.get('ext-link-type') or '').lower() == 'doi':
            href = next((v for k, v in d.attrib.items() if k.endswith('href')), '') or clean(d)
            n = norm_doi(href)
            if n:
                return n
    return ''


def parse_jats(path: Path) -> SourceResult:
    res = SourceResult(stem=path.stem, path=str(path))
    data = path.read_bytes()
    if b'<!ENTITY' in data:
        raise ValueError('internal DTD entity declarations refused')
    root = ET.fromstring(data)  # expat does not fetch external DTDs/entities
    front = _find_first(root, 'front')
    if front is not None:
        for aid in _find_all(front, 'article-id'):
            if (aid.get('pub-id-type') or '').lower() == 'doi':
                n = norm_doi(clean(aid))
                if n:
                    res.self_dois.add(n)
        at = _find_first(front, 'article-title')
        if at is not None and norm_title(clean(at)):
            res.self_titles.add(norm_title(clean(at)))
    unidentified = 0
    for ref in _find_all(root, 'ref'):
        cit = next((c for c in ref if local(c.tag) in CITATION_TAGS), ref)
        doi = _doi_from_pub_ids(cit)
        at = _find_first(cit, 'article-title')
        title = clean(at) if at is not None else ''
        year = ''
        ye = _find_first(cit, 'year')
        if ye is not None:
            m = YEAR_RE.search(clean(ye))
            year = m.group(1) if m else ''
        text = clean(cit)
        if not year:
            ys = YEAR_RE.findall(DOI_RE.sub(' ', text))
            year = ys[-1] if ys else ''
        if not doi:
            m = DOI_RE.search(text)
            doi = norm_doi(m.group(0)) if m else ''
        author = ''
        for pg in _find_all(cit, 'person-group'):
            if (pg.get('person-group-type') or 'author') == 'author':
                sn = _find_first(pg, 'surname')
                if sn is not None:
                    author = clean(sn)
                break
        if not doi and not title:
            unidentified += 1
            continue
        res.refs.append(Ref(doi, title, year, author))
    res.note = f'{len(res.refs)} refs; {unidentified} unidentifiable (no DOI, no title) skipped'
    res.status = 'ok' if res.refs else 'empty'
    return res


# ---------- PDF ----------

def pdf_text(path: Path) -> str:
    exe = shutil.which('pdftotext')
    if exe:
        out = subprocess.run([exe, '-layout', str(path.resolve()), '-'],
                             capture_output=True, text=True, timeout=300, check=True)
        return out.stdout
    from pypdf import PdfReader  # fallback when pdftotext is not installed
    reader = PdfReader(str(path))
    return '\f'.join((p.extract_text(extraction_mode='layout') or '') for p in reader.pages)


def parse_pdf(path: Path) -> SourceResult:
    res = SourceResult(stem=path.stem, path=str(path))
    text = pdf_text(path)
    if len(text.strip()) < 200:
        raise ValueError('no usable text layer (scanned PDF?)')
    m = DOI_RE.search(text[:6000])          # first DOI on the front page = the paper's own DOI
    own = norm_doi(m.group(0)) if m else ''
    if own:
        res.self_dois.add(own)
    text = text.replace('\f', '\n')        # page breaks must start a new line for the heading regex
    heads = list(REF_HEADING_RE.finditer(text))
    if heads:
        body = text[heads[-1].end():]
    else:
        inline = list(INLINE_REF_HEADING_RE.finditer(text))
        if not inline:
            res.status, res.note = 'empty', 'no References heading found'
            return res
        body = text[inline[-1].end():]      # heading merged into a 2-column line
        res.note = 'inline heading fallback; '
    prev = 0
    for m in DOI_RE.finditer(body):
        doi = norm_doi(m.group(0))
        chunk = body[prev:m.end()]
        prev = m.end()
        if not doi:
            continue
        ys = YEAR_RE.findall(DOI_RE.sub(' ', chunk))
        res.refs.append(Ref(doi, '', ys[-1] if ys else '', ''))
    res.note += f'{len(res.refs)} DOI refs after last References heading (PDF: DOI-only)'
    res.status = 'ok' if res.refs else 'empty'
    return res


def parse_source(path: Path) -> SourceResult:
    try:
        if path.suffix.lower() == '.xml':
            return parse_jats(path)
        if path.suffix.lower() == '.pdf':
            return parse_pdf(path)
        raise ValueError('unsupported file type')
    except Exception as exc:  # one bad file must not stop the run
        return SourceResult(stem=path.stem, path=str(path), status='error',
                            note=f'{type(exc).__name__}: {exc}')


# ---------- pooling ----------

def build_pool(results):
    """Return (rows, stats). rows: dicts with OUT_FIELDS, sorted by n_sources desc."""
    self_dois = set().union(*(r.self_dois for r in results)) if results else set()
    self_titles = set().union(*(r.self_titles for r in results)) if results else set()
    # Title -> DOI map from entries that have both, so title-only entries merge into DOI rows.
    title_doi = {}
    for r in results:
        for ref in r.refs:
            nt = norm_title(ref.title)
            if ref.doi and len(nt) >= MIN_TITLE_KEY:
                title_doi.setdefault(nt, ref.doi)
    agg = {}
    unkeyed = 0
    for r in results:
        for ref in r.refs:
            nt = norm_title(ref.title)
            doi = ref.doi or (title_doi.get(nt, '') if len(nt) >= MIN_TITLE_KEY else '')
            if doi:
                key = 'doi:' + doi
            elif len(nt) >= MIN_TITLE_KEY:
                key = 'title:' + nt
            else:
                unkeyed += 1
                continue
            e = agg.setdefault(key, {'doi': '', 'title': '', 'year': '', 'sources': set()})
            e['doi'] = e['doi'] or doi
            e['title'] = e['title'] or ref.title
            e['year'] = e['year'] or ref.year
            e['sources'].add(r.stem)
    rows, excluded = [], 0
    for e in agg.values():
        nt = norm_title(e['title'])
        if (e['doi'] and e['doi'] in self_dois) or (len(nt) >= MIN_TITLE_KEY and nt in self_titles):
            excluded += 1
            continue
        rows.append({'doi': e['doi'], 'title': e['title'], 'year': e['year'],
                     'n_sources': len(e['sources']), 'sources': ';'.join(sorted(e['sources']))})
    rows.sort(key=lambda r: (-r['n_sources'], r['title'].lower(), r['doi']))
    stats = {'unkeyed_dropped': unkeyed, 'source_papers_excluded': excluded}
    return rows, stats


def write_tsv(path: Path, rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=OUT_FIELDS, delimiter='\t',
                           extrasaction='ignore', lineterminator='\n')
        w.writeheader()
        for r in rows:
            w.writerow({k: ' '.join(str(v).split()) for k, v in r.items()})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('inputs', nargs='+', help='JATS .xml and/or .pdf source files')
    ap.add_argument('--out-dir', default='reference/literature')
    args = ap.parse_args(argv)

    results = [parse_source(Path(p)) for p in args.inputs]
    ok = [r for r in results if r.status == 'ok']
    print('Source files:')
    for r in results:
        print(f'  [{r.status:5}] {r.stem}: {r.note}')
    print(f'Parsed OK: {len(ok)} / {len(results)}; empty: {sum(r.status == "empty" for r in results)}; '
          f'failed (error): {sum(r.status == "error" for r in results)}')

    rows, stats = build_pool(results)
    out = Path(args.out_dir)
    write_tsv(out / 'citation_pool.tsv', rows)
    must = [r for r in rows if r['n_sources'] >= MUST_READ_MIN]
    write_tsv(out / 'MUST_READ_pool.tsv', must)
    print(f'Pool rows: {len(rows)} -> {out / "citation_pool.tsv"}')
    print(f'MUST_READ rows (n_sources>={MUST_READ_MIN}): {len(must)} -> {out / "MUST_READ_pool.tsv"}')
    print(f'Rows with n_sources>=2: {sum(r["n_sources"] >= 2 for r in rows)}')
    print(f'Dropped (no DOI, short title): {stats["unkeyed_dropped"]}; '
          f'source papers excluded from pool: {stats["source_papers_excluded"]}')
    print('Top 25 by n_sources:')
    for r in rows[:25]:
        print(f'  {r["n_sources"]:>2}  {r["title"] or "[no title] " + r["doi"]}')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
