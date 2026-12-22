"""Tests for verification/parsing in scripts/bridge_direction_structure.py (fabricated JSON, no API)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import bridge_direction_structure as ds
import bridge_synthesis as bs

Q = "Ridge reached r = 0.62 (95% CI 0.55-0.69) while random forest reached r = 0.71 (95% CI 0.66-0.76)."
F = {"result_per_class_as_reported": ("ridge 0.62; rf 0.71", Q), "metric_and_unit": ("Pearson r", "")}


def reply(**kw):
    lin = dict(model="ridge", value=0.62, uncertainty_type="CI", low=0.55, high=0.69, spread=None, quote=Q)
    nl = dict(model="rf", value=0.71, uncertainty_type="CI", low=0.66, high=0.76, spread=None, quote=Q)
    lin.update(kw.get("lin", {})); nl.update(kw.get("nl", {}))
    return dict(metric="Pearson r", higher_is_better=True, best_linear=lin, best_nonlinear=nl, same_split_confirmed=True)


def test_accept_and_feeds_synthesis():
    r, why = ds.build_row("1", reply(), F)
    assert why is None and r["lin_hi"] == "0.69" and r["interval_reported"] == "y" and r["higher_better"] == "y"
    assert bs.code_direction({"metric_and_unit": "Pearson r"}, r)[0] == "3"  # CIs 0.55-0.69 / 0.66-0.76 overlap


def test_number_not_in_quote_rejected():
    assert "lin:value=0.6_not_in_quote" in ds.build_row("1", reply(lin={"value": 0.6}), F)[1]


def test_substring_digit_not_accepted():
    # 0.5 is only a prefix of 0.55 / 0.56: token match, not substring match
    assert ds.build_row("1", reply(lin={"low": 0.5}), F)[0] is None


def test_invented_quote_rejected():
    assert "quote_not_in_extraction" in ds.build_row("1", reply(nl={"quote": "rf got 0.71 (CI 0.66-0.76) overall"}), F)[1]


def test_unicode_minus_and_whitespace_normalised():
    q = "Δ was −0.20 (CI −0.30–−0.10) for ridge and 0.10 for rf"
    f = {"result_per_class_as_reported": ("x 1", q)}
    o = reply(lin=dict(value=-0.20, low=-0.30, high=-0.10, quote=q), nl=dict(value=0.10, low=None, high=None, uncertainty_type="none", quote=q))
    r, why = ds.build_row("1", o, f)
    assert why is None and r["lin_lo"] == "-0.3"


def test_sd_spread_to_interval():
    q = "ridge 0.60 ± 0.05; random forest 0.70 ± 0.04"
    f = {"x": (q, "")}
    o = reply(lin=dict(value=0.60, uncertainty_type="SD", low=None, high=None, spread=0.05, quote=q),
              nl=dict(value=0.70, uncertainty_type="SD", low=None, high=None, spread=0.04, quote=q))
    r, why = ds.build_row("1", o, f)
    assert why is None and abs(float(r["nl_lo"]) - 0.66) < 1e-9 and r["lin_uncertainty_type"] == "SD"


def test_missing_value_is_incomplete_not_guessed():
    r, why = ds.build_row("1", reply(lin={"value": None, "low": None, "high": None}), F)
    assert r is None and why.startswith("incomplete")


def test_no_interval_gives_empty_cells_and_code4():
    o = reply(lin=dict(uncertainty_type="none", low=None, high=None), nl=dict(uncertainty_type="none", low=None, high=None))
    r, _ = ds.build_row("1", o, F)
    assert r["interval_reported"] == "n" and r["lin_lo"] == ""
    assert bs.code_direction({"metric_and_unit": "Pearson r"}, r)[0] == "4"


def test_bad_types_rejected():
    assert ds.build_row("1", reply(lin={"value": "0.62"}), F)[0] is None
    assert ds.build_row("1", reply(lin={"uncertainty_type": "sem"}), F)[0] is None
    assert ds.build_row("1", reply(lin={"low": 0.69, "high": 0.55}), F)[0] is None


def test_parse_reply_fence_trailer_and_empty():
    assert ds.parse_reply('```json\n{"a": 1}\n```\n[deepseek_usage] {"x": 1}') == {"a": 1}
    assert ds.parse_reply("") is None and ds.parse_reply("no json [deepseek_usage] {}") is None
    assert ds.parse_reply("{bad") is None


def test_has_quant():
    assert ds.has_quant({"result_per_class_as_reported": ("r=0.5", "")})
    assert not ds.has_quant({"result_per_class_as_reported": ("not stated", "")})
