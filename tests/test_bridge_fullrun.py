"""No-network tests for scripts/bridge_fullrun.py (JSON parsing, resume logic, XML parsing, dedup)."""
import json
import sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import bridge_fullrun as bf  # noqa: E402


def test_parse_json_reply_valid_and_noisy():
    assert bf.parse_json_reply('x {"tier": "core"} y\n[deepseek_usage] {"total": 1}') == {"tier": "core"}
    assert bf.parse_json_reply('```json\n{"a": {"b": 1}}\n```') == {"a": {"b": 1}}


def test_parse_json_reply_invalid():
    assert bf.parse_json_reply("no json") is None
    assert bf.parse_json_reply("{not json}") is None
    assert bf.parse_json_reply('[deepseek_usage] {"x": 1}') is None  # usage trailer is not a verdict


def test_parse_usage():
    assert bf.parse_usage('hi\n[deepseek_usage] {"prompt": 5, "completion": 2}')["prompt"] == 5
    assert bf.parse_usage("nothing") is None


def test_resume_skips_done_and_truncated_line(tmp_path):
    f = tmp_path / "s.jsonl"
    f.write_text(json.dumps({"pmid": "1"}) + "\n" + json.dumps({"pmid": "2"}) + '\n{"pmid": "3')
    done = bf.read_done_ids(f)
    assert done == {"1", "2"}
    recs = [{"pmid": str(i)} for i in range(1, 6)]
    assert [r["pmid"] for r in bf.pending(recs, done)] == ["3", "4", "5"]
    assert [r["pmid"] for r in bf.pending(recs, done, limit=2)] == ["3", "4"]
    assert bf.pending(recs, {"1", "2", "3", "4", "5"}) == []
    assert bf.read_done_ids(tmp_path / "missing.jsonl") == set()


def test_merge_found_by_dedup():
    m = bf.merge_found_by([("1", "Q1.3"), ("1", "Q1.1"), ("1", "Q1.3"), ("2", "Q1.4")])
    assert m == {"1": ["Q1.1", "Q1.3"], "2": ["Q1.4"]}


def test_parse_pubmed_xml():
    xml = (b"<S><PubmedArticle><MedlineCitation><PMID>42</PMID><Article><Journal><Title>J</Title>"
           b"<JournalIssue><PubDate><Year>2024</Year></PubDate></JournalIssue></Journal>"
           b"<ArticleTitle>A <i>b</i> title</ArticleTitle><Abstract><AbstractText>One.</AbstractText>"
           b"<AbstractText>Two.</AbstractText></Abstract></Article></MedlineCitation>"
           b"<PubmedData><ArticleIdList><ArticleId IdType='doi'>10.1/x</ArticleId></ArticleIdList></PubmedData>"
           b"</PubmedArticle></S>")
    r = bf.parse_pubmed_xml(xml)[0]
    assert (r["pmid"], r["title"], r["abstract"], r["year"], r["doi"]) == ("42", "A b title", "One. Two.", "2024", "10.1/x")


def test_cost_from_screen(tmp_path):
    f = tmp_path / "s.jsonl"
    rows = [{"valid_json": True, "usage": {"prompt": 10, "completion": 3}}, {"valid_json": False, "usage": None}]
    f.write_text("\n".join(json.dumps(r) for r in rows))
    assert bf.cost_from_screen(f) == {"records": 2, "valid_json": 1, "prompt_tokens": 10, "completion_tokens": 3}


@pytest.mark.skipif(not bf.QUERY_FILE.exists(), reason="Requires full handoff/bridge/queries/queries_iter5.tsv archive")
def test_frozen_prompt_and_queries():
    q = bf.load_queries()
    assert all(x in q for qs in bf.BRANCHES.values() for x in qs)
    bf.load_prompt()  # exits if sha mismatch
