"""Draw the PRISMA-style selection flow (figures/fig_flow.png by default).

All numbers are verified counts from protocols/v6/SEARCH_APPENDIX.md (each traced
to a project file there). Main path: Step 1 + Step 3 -> shortlist -> inventory.
Side box: Step 2 bridge search, which does not feed the shortlist.

Usage:
    python3 scripts/fig_flow.py [--output PATH]
"""
import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

DEFAULT_OUT = Path(__file__).resolve().parents[1] / "figures" / "fig_flow.png"
W, H = 4.9, 0.95  # box width / height (axis units)


def box(ax, x, y, text, fc="#ffffff", ec="#333333", w=W, h=H, bold=False):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h,
                                boxstyle="round,pad=0.04", fc=fc, ec=ec, lw=1.1))
    ax.text(x, y, text, ha="center", va="center", fontsize=7.8,
            weight="bold" if bold else "normal")


def arrow(ax, x0, y0, x1, y1, ls="-"):
    ax.annotate("", xy=(x1, y1), xytext=(x0, y0),
                arrowprops=dict(arrowstyle="-|>", lw=1.0, color="#333333", ls=ls))


def main():
    ap = argparse.ArgumentParser(description="Draw the PRISMA-style selection flow figure.")
    ap.add_argument("--output", default=str(DEFAULT_OUT), help="Output PNG path (default: figures/fig_flow.png)")
    args = ap.parse_args()
    out_path = Path(args.output)

    fig, ax = plt.subplots(figsize=(11, 11.5))
    ax.set_xlim(-0.6, 16)
    ax.set_ylim(0, 16.5)
    ax.axis("off")

    # stage labels
    for y, lab in [(15.3, "Identification"), (11.6, "Screening"), (6.4, "Eligibility"), (1.4, "Included")]:
        ax.text(-0.55, y, lab, rotation=90, ha="left", va="center", fontsize=10, weight="bold", color="#555555")

    # identification
    box(ax, 3.1, 15.6, "Step 1 PubMed: 43 queries, 63 runs (2026-11-08/09)\n"
                       "3,752 hits, 2,423 retrieved\n−81 in KB, −356 duplicates → 1,986 new", w=5.9, h=1.1)
    box(ax, 8.6, 15.6, "Europe PMC citation snowball\n26 seeds, one generation\n2,939 linked → 2,806 new", w=4.0, h=1.1)
    box(ax, 13.4, 15.6, "Step 3 replan PubMed: 6 queries\n(2026-11-10), 214 hits\n→ 136 new unique records", w=4.4, h=1.1)
    box(ax, 5.9, 13.4, "Step 1 candidates: 4,792 rows\n4,791 unique records (1 duplicate PMID)")
    arrow(ax, 3.1, 15.05, 5.0, 13.9)
    arrow(ax, 8.6, 15.05, 6.8, 13.9)

    # screening
    box(ax, 5.9, 11.4, "Title/abstract screen, pool A\nprotein-level target yes/unclear,\nnot a review, n = 359",
        w=4.7, h=1.05)
    arrow(ax, 5.9, 12.92, 5.9, 11.93)
    box(ax, 13.4, 11.4, "Pool B\nall replan records with an abstract\nn = 136", w=4.4)
    arrow(ax, 13.4, 15.05, 13.4, 11.88)

    box(ax, 8.6, 9.4, "Tagged from title + abstract (fixed schema)\nn = 495", w=5.8, bold=True)
    arrow(ax, 5.9, 10.87, 8.0, 9.88)
    arrow(ax, 13.4, 10.92, 9.2, 9.88)

    box(ax, 8.6, 7.6, "Target = protein abundance\nn = 170")
    arrow(ax, 8.6, 8.92, 8.6, 8.08)
    box(ax, 13.6, 8.5, "Excluded: target not protein\nabundance, n = 325", w=3.6, h=0.8, fc="#f3f3f3")
    arrow(ax, 8.6, 8.5, 11.8, 8.5)

    # eligibility
    box(ax, 8.6, 5.6, "SHORTLIST n = 155\n142 Step 1 (88 query, 54 snowball), 13 Step 3\nbulk 113, single-cell 37, both 5",
        w=5.8, h=1.1, bold=True, fc="#eef4fb")
    arrow(ax, 8.6, 7.12, 8.6, 6.15)
    box(ax, 13.6, 6.6, "Excluded: data type other (11)\nor not stated (4), n = 15", w=3.6, h=0.8, fc="#f3f3f3")
    arrow(ax, 8.6, 6.6, 11.8, 6.6)

    box(ax, 8.6, 3.5, "Full text read into extraction schema\nn = 129")
    arrow(ax, 8.6, 5.05, 8.6, 3.98)
    box(ax, 13.6, 4.4, "Full text not obtained / not read\nn = 26", w=3.6, h=0.8, fc="#f3f3f3")
    arrow(ax, 8.6, 4.4, 11.8, 4.4)

    # included
    box(ax, 8.6, 1.4, "Relevant n = 86 (32 fully, 54 partly)\nbulk 50, single-cell 34, both 2", w=5.0, h=1.0, bold=True, fc="#eaf6ea")
    arrow(ax, 8.6, 3.02, 8.6, 1.9)
    box(ax, 13.6, 2.3, "Not relevant on full text\nn = 43", w=3.6, h=0.8, fc="#f3f3f3")
    arrow(ax, 8.6, 2.3, 11.8, 2.3)

    # side boxes: history and unused bridge
    box(ax, 2.6, 7.4, "Earlier Step 1 frame (superseded)\n5,104 rows incl. 313 KB entries\n"
                      "excluded 2,015, passed 3,088\nfull text 171 → read 117\nstrict core 15, scored 29",
        w=4.4, h=1.9, fc="#fbfbfb", ec="#999999")
    arrow(ax, 3.55, 12.92, 2.4, 8.4, ls="--")
    box(ax, 2.6, 3.4, "Step 2 bridge search (2026-11-09)\n17 PubMed queries, 22,866 unique\n"
                      "pass 1 27,657 screened, pass 2 3,134\nincluded B1 359, B2 151\nNOT used for the shortlist",
        w=4.4, h=1.9, fc="#fbfbfb", ec="#999999")

    ax.set_title("Paper selection flow (counts verified from project files; see Appendix A)",
                 fontsize=10)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"wrote {out_path}")


if __name__ == "__main__":
    main()
