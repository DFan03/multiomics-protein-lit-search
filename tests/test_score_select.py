import hashlib, importlib.util, subprocess, sys
import pytest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts/score_select.py"


def run(out):
    r = subprocess.run([sys.executable, "-I", str(SCRIPT), "--out-dir", str(out)], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    return {f: hashlib.sha256((out / f).read_bytes()).hexdigest() for f in ("SELECTION.tsv", "funnel.tsv")}


@pytest.mark.skipif(not (ROOT / "search/screened.jsonl").exists(), reason="Requires full abstract-screened archive (excluded for publisher copyright)")
def test_deterministic_and_core15(tmp_path):
    a, b = run(tmp_path / "a"), run(tmp_path / "b")
    assert a == b
    rows = [l.split("\t") for l in (tmp_path / "a/SELECTION.tsv").read_text().splitlines()]
    h = rows[0]
    core = [r for r in rows[1:] if r[h.index("core")] == "Y"]
    assert len(core) == 15
    assert all(r[h.index("selected")] == "Y" for r in core)
    assert len({r[0] for r in rows[1:]}) == len(rows) - 1
