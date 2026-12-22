# Multi-Omics Protein Prediction — Literature Search & Appraisal Pipeline

Reproducible scripts, search queries, protocols, and derived summary tables supporting the systematic literature review comparing **linear** and **non-linear** models for predicting protein abundance from other omics layers (bulk proteomics and single-cell CITE-seq).

- **Repository:** <https://github.com/DFan03/multiomics-protein-lit-search>
- **Companion PoC benchmark repository:** <https://github.com/DFan03/multiomics-protein-poc-benchmark>

## Overview

The pipeline consists of two complementary, auditable literature streams:

1. **Stream 1 — Structured Systematic Search & Appraisal**
   - 43 PubMed queries (`Q01–Q43`, 63 executions across date windows), Europe PMC forward/backward citation snowballing (26 seeds), and a targeted 6-query replan search.
   - High-recall screening, full-text open-access retrieval, schema-based appraisal (`protocols/inventory/SCHEMA.md`), and deterministic recounting (`scripts/recount_v5.py`).
   - **Result:** 155 shortlisted records → 129 full texts read → **86 relevant studies** (32 fully relevant, 54 partly relevant; 50 bulk, 34 single-cell, 2 both), including **16 matched linear vs. non-linear contrasts** (8 with numeric same-metric deltas; `data/v6/recount.json`, `data/v6/MASTER_TABLE.md`).
   - An auxiliary bridge search protocol (`protocols/bridge/BRIDGE_PROTOCOL.md`, frozen 2026-11-09) informed methodological context without contributing records to the Stream 1 evidence base.

2. **Stream 2 — Shared-Benchmark Literature Search**
   - Citation chasing (Europe PMC & OpenAlex) and keyword/arXiv retrieval across three public shared benchmarks: **B1** (NCI-CPTAC DREAM Proteogenomics Challenge), **B2** (NeurIPS 2021 GEX2ADT), and **B3** (Kaggle 2022 / Open Problems CITE-seq).
   - **Result:** 551 unique deduplicated candidates (`data/benchmarks/CANDIDATES.tsv`) → 121 non-excluded → 117/121 (96.7%) full texts extracted and quote-verified → **9 Tier A**, **32 Tier B**, **23 Tier C**, and 53 excluded papers (`data/benchmarks/TIER_A_TABLE.md`).

## Repository Layout

```text
multiomics-protein-lit-search/
├── protocols/
│   ├── bridge/BRIDGE_PROTOCOL.md          # Frozen auxiliary bridge-search protocol
│   ├── inventory/SCHEMA.md                # Full-text extraction schema definition
│   ├── select/TWO_ARM_PROTOCOL.md         # Linear vs. non-linear model-class protocol
│   ├── select/rubric.md                   # Screening & selection rubric
│   └── v6/
│       ├── SEARCH_APPENDIX.md             # Full verbatim query & count audit appendix
│       ├── SEARCH_APPENDIX_SUMMARY.md     # Concise summary of evidence provenance
│       └── prisma_flow.md                 # PRISMA-style flow counts
├── data/
│   ├── search/
│   │   ├── queries.tsv                    # PubMed query strings (Q01–Q43)
│   │   ├── search_log.tsv                 # Timestamped hit/retrieval counts per query
│   │   └── seeds.txt                      # Citation snowball seed IDs
│   ├── select/
│   │   ├── funnel.tsv                     # Stream 1 selection funnel counts
│   │   └── SELECTION.tsv                  # Record-level scoring & selection decisions
│   ├── v6/
│   │   ├── recount.json                   # Canonical machine-readable counts
│   │   └── MASTER_TABLE.md                # Matched linear vs. non-linear contrast table
│   └── benchmarks/
│       ├── CANDIDATES.tsv                 # 551 deduplicated benchmark candidates
│       ├── retrieval_summary.json         # Source-by-source hit counts & anchor IDs
│       ├── screen_results.json            # Structured metadata & screening decisions
│       ├── TIER_A_TABLE.md                # Tier A/B shared-benchmark summary tables
│       └── UNAVAILABLE_DREAM_CITESEQ.md   # Log of unavailable full-text candidates
├── scripts/                               # Search, snowball, screening, extraction, recount & figure scripts
├── tools/                                 # Citation pool parsing & queue utilities
├── tests/                                 # Offline pytest unit-test suite
├── requirements.txt
└── LICENSE                                # MIT License
```

## Copyright & Privacy Statement

This public release contains **only** non-copyrighted search queries, query logs, public bibliographic identifiers (PMID/DOI/arXiv), methodological protocols, analysis/appraisal scripts, and derived count/summary tables.

Explicitly **excluded**:
- Publisher full-text PDFs and XMLs
- Publisher abstract text archives
- Restricted third-party supplementary spreadsheets
- Blind human-audit keys and manifests
- API keys, local credentials, and internal machine paths

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Optional environment variables (never hardcoded in scripts):

| Variable | Purpose |
|---|---|
| `NCBI_API_KEY` | Raises PubMed E-utilities rate limits during retrieval |
| `DEEPSEEK_API_KEY` | Required only for optional LLM-assisted extraction (`scripts/deepseek_extract_benchmarks.py`) |
| `CONTACT_EMAIL` | Optional polite contact email sent in Crossref/Europe PMC `User-Agent` headers |
| `DEEPSEEK_DELEGATE` / `SCREENING_API_CMD` | Optional path to a local LLM CLI wrapper for legacy batch-screening scripts |

## Reproducing Key Steps

### 1. Run the offline unit tests

```bash
pytest -v tests/
```

Archive-dependent regression tests that require excluded copyright-protected inputs (raw abstract archives or internal intermediate tables) are automatically skipped when those local files are absent.

### 2. Re-run the PubMed structured search

```bash
python3 scripts/run_search.py --root . --ids Q01,Q02 --retmax 200 --dp 2019:2026
```

Queries are read from `data/search/queries.tsv` (or `search/queries.tsv` if present). Results are written to `search/search_log.tsv` and `search/candidates.jsonl` (git-ignored).

### 3. Re-run the shared-benchmark retrieval & quote verification

```bash
# Retrieve candidate metadata from Europe PMC, OpenAlex, and arXiv
python3 scripts/fetch_benchmark_candidates.py

# Supplement metadata & open-access PDF links
python3 scripts/fetch_benchmark_supplement.py

# Fetch open-access full texts (writes to git-ignored local folders)
python3 scripts/fetch_benchmark_fulltexts.py

# Optional LLM-assisted extraction (requires DEEPSEEK_API_KEY)
export DEEPSEEK_API_KEY=<your-api-key>
python3 scripts/deepseek_extract_benchmarks.py --cids BM-0180

# Verify extracted inline quotes against local full-text files
python3 scripts/verify_benchmark_quotes.py
```

### 4. Rebuild figures from derived summary files

```bash
python3 scripts/fig_flow.py --output figures/fig_flow.png
python3 scripts/fig_matched.py --input data/v6/recount.json --output figures/fig_matched.png
```

Both scripts create the output directory automatically and default to `figures/`.

*(Note: Step 3 benchmark fetch/extract/quote-verification scripts create and read local working files under `handoff/benchmarks/` in the order shown above.)*

## License

Released under the [MIT License](LICENSE).
