"""Figure: nonlinear minus linear delta per matched study (numeric deltas only).

Reads data/v6/recount.json (or falls back to handoff/v6/recount.json).
Writes figures/fig_matched.png by default.

Usage:
    python3 scripts/fig_matched.py [--input PATH] [--output PATH]

Positive = nonlinear better (error metrics sign-flipped). No CI is drawn because
no matched study reports a numeric interval for the delta (DREAM CIs are figure-only).
"""
import argparse
import json
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_INPUT = os.path.join(ROOT, "data", "v6", "recount.json")
FALLBACK_INPUT = os.path.join(ROOT, "handoff", "v6", "recount.json")
DEFAULT_OUT = os.path.join(ROOT, "figures", "fig_matched.png")

CITE = {"24564391": "Zur and Tuller 2013", "32710834": "Yang et al. 2020 (DREAM)",
        "42747208": "Arnaout et al. 2026", "41816284": "Tsai et al. 2026",
        "34550730": "Becht et al. 2021*", "37798250": "Yang et al. 2023",
        "38438709": "Hanhart et al. 2024", "40404617": "Kirchgaessner et al. 2025*"}
METRIC = {"24564391": "r, across genes", "32710834": "r, per protein", "42747208": "r, per gene",
          "41816284": "r, per protein", "34550730": "AUC", "37798250": "r",
          "38438709": "RMSE (flipped)", "40404617": "MAE (flipped)"}
WITHIN_PROTEOMICS = {"34550730", "40404617"}


def resolve_input(path: str | None) -> str:
    if path:
        return path
    if os.path.exists(DEFAULT_INPUT):
        return DEFAULT_INPUT
    return FALLBACK_INPUT


def main():
    ap = argparse.ArgumentParser(description="Plot nonlinear minus linear deltas for matched studies.")
    ap.add_argument("--input", default=None, help="Path to recount.json (default: data/v6/recount.json)")
    ap.add_argument("--output", default=DEFAULT_OUT, help="Output PNG path (default: figures/fig_matched.png)")
    args = ap.parse_args()

    in_path = resolve_input(args.input)
    out_path = args.output
    with open(in_path, encoding="utf-8") as fh:
        rec = json.load(fh)

    ids = rec["matched"]["ids"]
    panels = {"bulk": [], "single-cell": []}
    sc_cross = []
    sc_within = []
    for pid in rec["matched"]["with_numeric_delta"]:
        m = ids[pid]
        if m["dt"] in ("single_cell", "both"):
            target = sc_within if pid in WITHIN_PROTEOMICS else sc_cross
            for label, d in m["delta"]:
                target.append((f"{CITE[pid]}: {label} [{METRIC[pid]}]", d))
        else:
            for label, d in m["delta"]:
                panels["bulk"].append((f"{CITE[pid]}: {label} [{METRIC[pid]}]", d))

    panels["single-cell"] = sc_cross + sc_within

    fig, axes = plt.subplots(2, 1, figsize=(8.5, 8.2), sharex=True,
                             gridspec_kw={"height_ratios": [len(panels["bulk"]), len(panels["single-cell"])]})

    panel_titles = {
        "bulk": "Bulk (3 cross-omics studies)",
        "single-cell": "Single-cell (3 cross-omics + 2 within-proteomics* comparators)",
    }

    for ax, (facet, rows) in zip(axes, panels.items()):
        y = list(range(len(rows)))[::-1]
        vals = [d for _, d in rows]
        ax.axvline(0, color="#888", lw=1)
        if facet == "single-cell" and sc_cross and sc_within:
            # Visual separator between cross-omics (top) and within-proteomics* (bottom)
            sep_y = len(sc_within) - 0.5
            ax.axhline(sep_y, color="#999999", ls="--", lw=0.9, zorder=2)
        ax.scatter(vals, y, color=["#2b6cb0" if v > 0 else "#c05621" for v in vals], zorder=3, s=36)
        ax.set_yticks(y)
        ax.set_yticklabels([lab for lab, _ in rows], fontsize=8)
        ax.set_title(panel_titles[facet], fontsize=10)
        ax.set_xlabel("delta = nonlinear minus linear (positive = nonlinear better)", fontsize=8)
        ax.grid(axis="x", alpha=0.3)
        ax.set_xlim(-0.1, 0.4)

    fig.suptitle("Matched linear vs nonlinear contrasts with a numeric delta\n"
                 "(8 studies: 6 of 14 cross-omics, 2 within-proteomics*; 86 relevant)", fontsize=10)
    fig.text(0.01, 0.01,
             "Metrics differ between studies (r, AUC, RMSE, MAE): deltas are not comparable across rows and\n"
             "must not be pooled. No study reports a numeric CI for the delta (DREAM: bootstrap CIs in figures\n"
             "only; breast non-overlapping, ovarian overlapping). No uncertainty drawn for that reason.\n"
             "* Within-proteomics mechanistic comparator (protein predicted from other proteins).",
             fontsize=7, va="bottom")
    fig.tight_layout(rect=(0, 0.1, 1, 0.94))
    out_dir = os.path.dirname(os.path.abspath(out_path))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    fig.savefig(out_path, dpi=200)
    plt.close(fig)
    print("wrote", out_path, {k: len(v) for k, v in panels.items()})


if __name__ == "__main__":
    main()
