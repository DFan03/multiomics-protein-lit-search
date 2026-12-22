import importlib.util
import sys
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    'citation_pool', Path(__file__).resolve().parent.parent / 'tools' / 'citation_pool.py')
cp = importlib.util.module_from_spec(_spec)
sys.modules['citation_pool'] = cp  # needed by dataclasses
_spec.loader.exec_module(cp)

SRC_A = """<?xml version="1.0"?>
<article xmlns:xlink="http://www.w3.org/1999/xlink">
 <front><article-meta>
  <article-id pub-id-type="doi">10.1000/self.a</article-id>
  <title-group><article-title>Our own paper about folding</article-title></title-group>
 </article-meta></front>
 <back><ref-list>
  <ref id="r1"><mixed-citation><person-group person-group-type="author"><name><surname>Jumper</surname></name></person-group>
   <year>2021</year><article-title>Highly accurate protein structure prediction</article-title>
   <source>Nature</source><pub-id pub-id-type="doi">10.1038/S41586-021-03819-2</pub-id></mixed-citation></ref>
  <ref id="r2"><element-citation publication-type="journal"><person-group person-group-type="author"><name><surname>Abramson</surname></name></person-group>
   <article-title>Accurate structure prediction of biomolecular interactions</article-title><year>2024</year>
   <pub-id pub-id-type="doi">10.1038/s41586-024-07487-w</pub-id></element-citation></ref>
  <ref id="r3"><mixed-citation>Krishna R. Generalised biomolecular modeling. Science. 2024. doi: 10.1000/self.a</mixed-citation></ref>
  <ref id="r4"><mixed-citation><person-group person-group-type="author"><name><surname>Anon</surname></name></person-group>
   <article-title>Short</article-title><year>2001</year></mixed-citation></ref>
 </ref-list></back>
</article>
"""

SRC_B = """<?xml version="1.0"?>
<article><front><article-meta>
  <article-id pub-id-type="doi">10.1000/self.b</article-id>
  <title-group><article-title>Another paper</article-title></title-group>
</article-meta></front>
<back><ref-list>
  <ref id="b1"><mixed-citation><article-title>Highly accurate protein structure prediction</article-title>
   <year>2021</year><pub-id pub-id-type="doi">10.1038/s41586-021-03819-2</pub-id></mixed-citation></ref>
  <ref id="b2"><mixed-citation><article-title>Our own paper about folding</article-title><year>2023</year></mixed-citation></ref>
  <ref id="b3"><mixed-citation><article-title>Title only reference with no DOI in this file here</article-title><year>2019</year></mixed-citation></ref>
</ref-list></back></article>
"""


def test_parse_jats_fields(tmp_path):
    p = tmp_path / 'src_a.xml'
    p.write_text(SRC_A, encoding='utf-8')
    r = cp.parse_jats(p)
    assert r.status == 'ok'
    assert r.self_dois == {'10.1000/self.a'}
    assert r.self_titles == {cp.norm_title('Our own paper about folding')}
    dois = [x.doi for x in r.refs]
    assert '10.1038/s41586-021-03819-2' in dois          # lowercased
    assert '10.1038/s41586-024-07487-w' in dois           # element-citation path
    assert '10.1000/self.a' in dois                       # DOI fallback from text
    jum = next(x for x in r.refs if x.doi.startswith('10.1038/s41586-021'))
    assert jum.year == '2021' and jum.first_author == 'Jumper'
    assert 'Highly accurate' in jum.title
    assert all(x.title != 'Short' or x.year == '2001' for x in r.refs)


def test_entity_declarations_refused(tmp_path):
    p = tmp_path / 'evil.xml'
    p.write_text('<!DOCTYPE a [<!ENTITY x SYSTEM "file:///etc/hosts">]><a>&x;</a>', encoding='utf-8')
    r = cp.parse_source(p)
    assert r.status == 'error' and 'refused' in r.note


def test_pool_dedup_and_self_exclusion(tmp_path):
    pa, pb = tmp_path / 'src_a.xml', tmp_path / 'src_b.xml'
    pa.write_text(SRC_A, encoding='utf-8')
    pb.write_text(SRC_B, encoding='utf-8')
    results = [cp.parse_source(pa), cp.parse_source(pb)]
    rows, stats = cp.build_pool(results)
    by_doi = {r['doi']: r for r in rows}
    # Jumper cited by both sources -> one row, n_sources 2 (DOI case-insensitive match,
    # and the title-only reference in B merges into the DOI row)
    jum = by_doi['10.1038/s41586-021-03819-2']
    assert jum['n_sources'] == 2 and jum['sources'] == 'src_a;src_b'
    # the sources themselves are excluded (self DOIs and self titles)
    assert '10.1000/self.a' not in by_doi and '10.1000/self.b' not in by_doi
    assert all('Our own paper' not in r['title'] for r in rows)
    assert rows[0]['n_sources'] >= rows[-1]['n_sources']  # sorted desc
    assert stats['source_papers_excluded'] >= 1


def test_write_tsv_header(tmp_path):
    out = tmp_path / 'x.tsv'
    cp.write_tsv(out, [{'doi': '10.1/x', 'title': 'T\tab', 'year': '2020', 'n_sources': 3, 'sources': 'a;b;c'}])
    lines = out.read_text(encoding='utf-8').splitlines()
    assert lines[0] == 'doi\ttitle\tyear\tn_sources\tsources'
    assert len(lines) == 2 and lines[1].count('\t') == 4


@pytest.mark.parametrize('raw,expected', [
    ('https://doi.org/10.1038/ABC.1).', '10.1038/abc.1'),
    ('doi: 10.1000/xyz,', '10.1000/xyz'),
    ('not a doi', ''),
])
def test_norm_doi(raw, expected):
    assert cp.norm_doi(raw) == expected
