#!/usr/bin/env python3
"""
Alnum-normalised verbatim quote verifier for handoff/benchmarks/out/*.json.
Checks every quote in `quotes` and `leaderboard_rows[*].verbatim_quote` against
the corresponding local `.txt` file (PDF files are noted as multimodal-read and
flagged if no .txt is available).
"""
import json
import re
from pathlib import Path

OUT_DIR = Path("handoff/benchmarks/out")
TXT_DIR = Path("handoff/benchmarks/text")
PDF_DIR = Path("handoff/benchmarks/pdf")


def alnum(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower())


def main():
    files = sorted(OUT_DIR.glob("BM-*.json"))
    total_q, matched_q, pdf_only_q, missed = 0, 0, 0, []
    for f in files:
        d = json.loads(f.read_text(encoding="utf-8"))
        cid = d.get("cid", f.stem)
        txt_p = TXT_DIR / f"{cid}.txt"
        pdf_p = PDF_DIR / f"{cid}.pdf"
        quotes = []
        for q in d.get("quotes") or []:
            if q.get("quote"):
                quotes.append((q.get("field", "quote"), q["quote"], q.get("location", "")))
        for i, row in enumerate(d.get("leaderboard_rows") or []):
            if row.get("verbatim_quote"):
                quotes.append((f"row[{i}]:{row.get('method_name','')}", row["verbatim_quote"], row.get("location", "")))

        if txt_p.exists():
            norm_src = alnum(txt_p.read_text(encoding="utf-8", errors="replace"))
            for lbl, qt, loc in quotes:
                total_q += 1
                nq = alnum(qt)
                if len(nq) >= 8 and nq in norm_src:
                    matched_q += 1
                else:
                    missed.append((cid, lbl, loc, qt))
        elif pdf_p.exists():
            pdf_only_q += len(quotes)
            print(f"  {cid}: {len(quotes)} quotes from PDF (requires pdftotext/visual check)")
        else:
            print(f"  {cid}: no source file found")

    print(f"\nQuote check summary: {matched_q}/{total_q} txt quotes matched alnum-normalised ({pdf_only_q} PDF-only quotes).")
    if missed:
        print(f"Missed ({len(missed)}):")
        for cid, lbl, loc, qt in missed[:20]:
            print(f"  [{cid}] {lbl} ({loc}): {qt}")


if __name__ == "__main__":
    main()
