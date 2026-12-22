# Search appendix (v6): every executed search, the citation snowball, the screening steps and the 155-shortlist rule

Built 2026-11-10 from project files only. Each number names its source file. Query strings are copied verbatim by a script from the source files listed (`search/search_log.tsv`, `handoff/bridge/queries/queries_iter5.tsv`), except the Step-3 replan queries, which are in no repo file. Those were recovered verbatim from the archived session log (timestamp 2026-11-10T07:27:20Z) and are recorded here for the first time.

Dates: Step 1 dates come from the `date` column of `search/search_log.tsv` (written by `search/run_search.py` at run time). Step 2 dates come from the `run_date` column of `handoff/bridge/full/retrieval_counts.tsv`. Step 3 dates come from the transcript timestamp and the file date of `handoff/replan/search2_ids.json` (Nov 10 08:27 local). No date below is inferred from a file date alone, except where marked.

## Overview: what feeds the final evidence set

| Stage | Date | Feeds the 155 shortlist / 129-record inventory? |
|---|---|---|
| Step 1: 43 PubMed queries + Europe PMC snowball (4,791 unique records) | 2026-11-08/09 | **Yes.** 142 of 155 shortlisted records come from `search/screened.jsonl` |
| Step 1 knowledge-base pool (313 bib entries) | before 2026-11-08 | **No.** The tagging pool for the shortlist was drawn from `search/screened.jsonl` only |
| Step 2 bridge search, Branch 1 and Branch 2 (22,866 records) | 2026-11-09 | **No.** The shortlist was built only from `handoff/replan/tag_all.jsonl` + `tag_search2.jsonl`. Eight shortlisted records are also in the bridge included sets (7 B1, 1 B2), but they entered through Step 1. No PMID in `docs/REVIEW_DRAFT_v5.md` is included only through the bridge |
| Step 3 replan PubMed search (6 queries, 136 new records) | 2026-11-10 | **Yes.** 13 of 155 shortlisted records. This search is **not mentioned** in draft v5 section 4 |

## Step 1: first search (PubMed, 43 query strings, 63 executions)

Script: `search/run_search.py` (NCBI esearch, `sort=relevance`, `retmax` 200). Q01-Q20 were run twice, once with the `2019:2026[dp]` window and once with `1990:2018[dp]`. Q21-Q43 used `1990:2026[dp]`. Records already in the knowledge base (`reference/literature/papers/*.md`, column "already in KB") and records already found by an earlier query ("dup.") were not added. Four executions hit the 200 cap (Q01 586 hits, Q06 478, Q09 702, Q20 363; all in the 2019:2026 window), so 1,329 lower-ranked hits were never retrieved.

Section codes (from `search/queries.tsv`): S1 core protein-from-omics prediction, S2 RNA-protein and titer prediction, S3 dry-wet loop, S4 evaluation pitfalls (leakage, sample size, baselines).

| id | date (log) | database | filters | exact query | hits | retrieved | already in KB | dup. of earlier query | new | used for |
|---|---|---|---|---|---:|---:|---:|---:|---:|---|
| Q01 | 2026-11-08 | PubMed | 2019:2026[dp]; sort=relevance | `(multiomic*[tiab] OR "multi-omic*"[tiab] OR "multi-omics"[tiab]) AND (proteom*[tiab] OR "protein abundance"[tiab] OR "protein expression"[tiab]) AND (predict*[tiab] OR imput*[tiab]) AND ("deep learning"[tiab] OR "neural network*"[tiab] OR autoencoder*[tiab] OR "machine learning"[tiab])` | 586 | 200 | 3 | 0 | 197 | Step 1 S1 (core: protein prediction from omics) |
| Q02 | 2026-11-08 | PubMed | 2019:2026[dp]; sort=relevance | `("surface protein*"[tiab] OR "CITE-seq"[tiab] OR "antibody-derived tag*"[tiab]) AND (predict*[tiab] OR imput*[tiab] OR translat*[tiab]) AND (RNA[tiab] OR transcriptom*[tiab] OR ATAC[tiab]) AND (benchmark*[tiab] OR compar*[tiab] OR linear[tiab])` | 70 | 70 | 6 | 0 | 64 | Step 1 S1 (core: protein prediction from omics) |
| Q03 | 2026-11-08 | PubMed | 2019:2026[dp]; sort=relevance | `("cross-modal*"[tiab] OR "cross-omics"[tiab] OR "modality translation"[tiab] OR "cross-modality"[tiab]) AND protein*[tiab] AND (predict*[tiab] OR translat*[tiab] OR imput*[tiab]) AND (omic*[tiab] OR transcriptom*[tiab] OR "single-cell"[tiab])` | 56 | 56 | 6 | 2 | 48 | Step 1 S1 (core: protein prediction from omics) |
| Q04 | 2026-11-08 | PubMed | 2019:2026[dp]; sort=relevance | `(proteogenom*[tiab] OR CPTAC[tiab]) AND (predict*[tiab] OR imput*[tiab]) AND ("protein abundance"[tiab] OR "protein level*"[tiab] OR proteom*[tiab]) AND ("machine learning"[tiab] OR "deep learning"[tiab] OR "neural network*"[tiab] OR regression[tiab])` | 117 | 117 | 5 | 7 | 105 | Step 1 S1 (core: protein prediction from omics) |
| Q05 | 2026-11-08 | PubMed | 2019:2026[dp]; sort=relevance | `DREAM challenge[tiab] AND (proteom*[tiab] OR "protein abundance"[tiab]) AND predict*[tiab]` | 1 | 1 | 0 | 1 | 0 | Step 1 S1 (core: protein prediction from omics) |
| Q06 | 2026-11-08 | PubMed | 2019:2026[dp]; sort=relevance | `(proteom*[tiab] OR "plasma protein*"[tiab]) AND predict*[tiab] AND (metabolom*[tiab] OR methylation[tiab] OR genotype*[tiab] OR "polygenic"[tiab]) AND ("machine learning"[tiab] OR "deep learning"[tiab] OR "elastic net"[tiab] OR "neural network*"[tiab])` | 478 | 200 | 1 | 79 | 120 | Step 1 S1 (core: protein prediction from omics) |
| Q07 | 2026-11-08 | PubMed | 2019:2026[dp]; sort=relevance | `(proteom*[tiab]) AND (imput*[tiab] OR "missing value*"[tiab]) AND (transcriptom*[tiab] OR "multi-omic*"[tiab]) AND ("deep learning"[tiab] OR autoencoder*[tiab] OR "neural network*"[tiab] OR "machine learning"[tiab])` | 25 | 25 | 5 | 7 | 13 | Step 1 S1 (core: protein prediction from omics) |
| Q08 | 2026-11-08 | PubMed | 2019:2026[dp]; sort=relevance | `(multimodal[tiab] OR "multi-modal"[tiab]) AND (VAE[tiab] OR autoencoder[tiab] OR "mixture of experts"[tiab] OR "product of experts"[tiab]) AND (protein*[tiab]) AND (RNA[tiab] OR ATAC[tiab] OR chromatin[tiab]) AND (predict*[tiab] OR imput*[tiab])` | 3 | 3 | 0 | 1 | 2 | Step 1 S1 (core: protein prediction from omics) |
| Q09 | 2026-11-08 | PubMed | 2019:2026[dp]; sort=relevance | `(mRNA[tiab] OR transcript*[tiab]) AND ("protein abundance"[tiab] OR "protein level*"[tiab] OR proteome[tiab]) AND predict*[tiab] AND ("machine learning"[tiab] OR "deep learning"[tiab] OR "neural network*"[tiab] OR regression[tiab])` | 702 | 200 | 6 | 28 | 166 | Step 1 S2 (RNA-protein / titer) |
| Q10 | 2026-11-08 | PubMed | 2019:2026[dp]; sort=relevance | `("translation efficiency"[tiab] OR "ribosome profiling"[tiab] OR "protein turnover"[tiab] OR "protein half-life"[tiab]) AND ("protein abundance"[tiab] OR proteome[tiab]) AND predict*[tiab] AND (mRNA[tiab] OR transcript*[tiab])` | 29 | 29 | 1 | 1 | 27 | Step 1 S2 (RNA-protein / titer) |
| Q11 | 2026-11-08 | PubMed | 2019:2026[dp]; sort=relevance | `("CHO cell*"[tiab] OR "Chinese hamster ovary"[tiab]) AND (titer[tiab] OR titre[tiab] OR productivity[tiab] OR "recombinant protein*"[tiab]) AND (transcriptom*[tiab] OR proteom*[tiab] OR "multi-omic*"[tiab] OR metabolom*[tiab]) AND (predict*[tiab] OR "machine learning"[tiab] OR model*[tiab])` | 26 | 26 | 3 | 0 | 23 | Step 1 S2 (RNA-protein / titer) |
| Q12 | 2026-11-08 | PubMed | 2019:2026[dp]; sort=relevance | `("HEK293"[tiab] OR Pichia[tiab] OR "Escherichia coli"[tiab] OR "host cell*"[tiab]) AND ("recombinant protein*"[tiab] OR "protein expression"[tiab] OR titer[tiab]) AND (transcriptom*[tiab] OR proteom*[tiab] OR "multi-omic*"[tiab]) AND ("machine learning"[tiab] OR predict*[tiab])` | 42 | 42 | 1 | 1 | 40 | Step 1 S2 (RNA-protein / titer) |
| Q13 | 2026-11-08 | PubMed | 2019:2026[dp]; sort=relevance | `("protein-to-mRNA"[tiab] OR "mRNA-protein"[tiab] OR "RNA-protein"[tiab]) AND (correlat*[tiab] OR concordan*[tiab]) AND predict*[tiab] AND (omic*[tiab] OR proteom*[tiab])` | 25 | 25 | 1 | 0 | 24 | Step 1 S2 (RNA-protein / titer) |
| Q14 | 2026-11-08 | PubMed | 2019:2026[dp]; sort=relevance | `("active learning"[tiab] OR "Bayesian optimi*"[tiab] OR "closed-loop"[tiab] OR "closed loop"[tiab] OR "design-build-test-learn"[tiab] OR "lab-in-the-loop"[tiab] OR "self-driving"[tiab]) AND ("protein expression"[tiab] OR titer[tiab] OR titre[tiab] OR proteom*[tiab] OR "recombinant protein*"[tiab]) AND (omic*[tiab] OR transcriptom*[tiab] OR proteom*[tiab])` | 41 | 41 | 0 | 4 | 37 | Step 1 S3 (dry-wet loop) |
| Q15 | 2026-11-08 | PubMed | 2019:2026[dp]; sort=relevance | `("active learning"[tiab] OR "Bayesian optimi*"[tiab] OR "design of experiments"[tiab]) AND ("cell culture"[tiab] OR bioprocess[tiab] OR "media"[tiab] OR "cell line"[tiab]) AND (titer[tiab] OR titre[tiab] OR productivity[tiab] OR "protein production"[tiab])` | 67 | 67 | 1 | 0 | 66 | Step 1 S3 (dry-wet loop) |
| Q16 | 2026-11-08 | PubMed | 2019:2026[dp]; sort=relevance | `(omics[tiab] OR proteom*[tiab] OR transcriptom*[tiab]) AND ("iterative"[tiab] OR "sequential"[tiab] OR "experimental feedback"[tiab] OR "model update"[tiab] OR retrain*[tiab]) AND ("protein expression"[tiab] OR "protein abundance"[tiab] OR titer[tiab]) AND ("machine learning"[tiab] OR "deep learning"[tiab])` | 2 | 2 | 0 | 0 | 2 | Step 1 S3 (dry-wet loop) |
| Q17 | 2026-11-08 | PubMed | 2019:2026[dp]; sort=relevance | `(leakage[tiab] OR "data leakage"[tiab]) AND (omics[tiab] OR proteom*[tiab] OR transcriptom*[tiab]) AND ("machine learning"[tiab] OR "deep learning"[tiab])` | 62 | 62 | 2 | 1 | 59 | Step 1 S4 (evaluation pitfalls) |
| Q18 | 2026-11-08 | PubMed | 2019:2026[dp]; sort=relevance | `("deep learning"[tiab] OR "neural network*"[tiab]) AND (linear[tiab] OR "simple baseline*"[tiab] OR "elastic net"[tiab] OR "logistic regression"[tiab]) AND (omics[tiab] OR transcriptom*[tiab] OR proteom*[tiab]) AND (benchmark*[tiab] OR "head-to-head"[tiab] OR "fails to outperform"[tiab] OR "does not outperform"[tiab])` | 28 | 28 | 4 | 2 | 22 | Step 1 S4 (evaluation pitfalls) |
| Q19 | 2026-11-08 | PubMed | 2019:2026[dp]; sort=relevance | `("sample size"[tiab] OR "learning curve*"[tiab] OR "training set size"[tiab]) AND (omics[tiab] OR transcriptom*[tiab] OR proteom*[tiab]) AND ("deep learning"[tiab] OR "machine learning"[tiab])` | 156 | 156 | 8 | 4 | 144 | Step 1 S4 (evaluation pitfalls) |
| Q20 | 2026-11-08 | PubMed | 2019:2026[dp]; sort=relevance | `(review[pt] OR "systematic review"[tiab]) AND (multi-omic*[tiab] OR multiomic*[tiab]) AND (proteom*[tiab]) AND (integrat*[tiab]) AND ("deep learning"[tiab] OR "machine learning"[tiab])` | 363 | 200 | 5 | 82 | 113 | Step 1 S1 (core: protein prediction from omics) |
| Q01 | 2026-11-08 | PubMed | 1990:2018[dp]; sort=relevance | `(multiomic*[tiab] OR "multi-omic*"[tiab] OR "multi-omics"[tiab]) AND (proteom*[tiab] OR "protein abundance"[tiab] OR "protein expression"[tiab]) AND (predict*[tiab] OR imput*[tiab]) AND ("deep learning"[tiab] OR "neural network*"[tiab] OR autoencoder*[tiab] OR "machine learning"[tiab])` | 7 | 7 | 0 | 0 | 7 | Step 1 S1 (core: protein prediction from omics) |
| Q02 | 2026-11-08 | PubMed | 1990:2018[dp]; sort=relevance | `("surface protein*"[tiab] OR "CITE-seq"[tiab] OR "antibody-derived tag*"[tiab]) AND (predict*[tiab] OR imput*[tiab] OR translat*[tiab]) AND (RNA[tiab] OR transcriptom*[tiab] OR ATAC[tiab]) AND (benchmark*[tiab] OR compar*[tiab] OR linear[tiab])` | 34 | 34 | 0 | 0 | 34 | Step 1 S1 (core: protein prediction from omics) |
| Q03 | 2026-11-08 | PubMed | 1990:2018[dp]; sort=relevance | `("cross-modal*"[tiab] OR "cross-omics"[tiab] OR "modality translation"[tiab] OR "cross-modality"[tiab]) AND protein*[tiab] AND (predict*[tiab] OR translat*[tiab] OR imput*[tiab]) AND (omic*[tiab] OR transcriptom*[tiab] OR "single-cell"[tiab])` | 6 | 6 | 0 | 1 | 5 | Step 1 S1 (core: protein prediction from omics) |
| Q04 | 2026-11-08 | PubMed | 1990:2018[dp]; sort=relevance | `(proteogenom*[tiab] OR CPTAC[tiab]) AND (predict*[tiab] OR imput*[tiab]) AND ("protein abundance"[tiab] OR "protein level*"[tiab] OR proteom*[tiab]) AND ("machine learning"[tiab] OR "deep learning"[tiab] OR "neural network*"[tiab] OR regression[tiab])` | 7 | 7 | 0 | 1 | 6 | Step 1 S1 (core: protein prediction from omics) |
| Q05 | 2026-11-08 | PubMed | 1990:2018[dp]; sort=relevance | `DREAM challenge[tiab] AND (proteom*[tiab] OR "protein abundance"[tiab]) AND predict*[tiab]` | 0 | 0 | 0 | 0 | 0 | Step 1 S1 (core: protein prediction from omics) |
| Q06 | 2026-11-08 | PubMed | 1990:2018[dp]; sort=relevance | `(proteom*[tiab] OR "plasma protein*"[tiab]) AND predict*[tiab] AND (metabolom*[tiab] OR methylation[tiab] OR genotype*[tiab] OR "polygenic"[tiab]) AND ("machine learning"[tiab] OR "deep learning"[tiab] OR "elastic net"[tiab] OR "neural network*"[tiab])` | 13 | 13 | 0 | 4 | 9 | Step 1 S1 (core: protein prediction from omics) |
| Q07 | 2026-11-08 | PubMed | 1990:2018[dp]; sort=relevance | `(proteom*[tiab]) AND (imput*[tiab] OR "missing value*"[tiab]) AND (transcriptom*[tiab] OR "multi-omic*"[tiab]) AND ("deep learning"[tiab] OR autoencoder*[tiab] OR "neural network*"[tiab] OR "machine learning"[tiab])` | 1 | 1 | 0 | 0 | 1 | Step 1 S1 (core: protein prediction from omics) |
| Q08 | 2026-11-08 | PubMed | 1990:2018[dp]; sort=relevance | `(multimodal[tiab] OR "multi-modal"[tiab]) AND (VAE[tiab] OR autoencoder[tiab] OR "mixture of experts"[tiab] OR "product of experts"[tiab]) AND (protein*[tiab]) AND (RNA[tiab] OR ATAC[tiab] OR chromatin[tiab]) AND (predict*[tiab] OR imput*[tiab])` | 0 | 0 | 0 | 0 | 0 | Step 1 S1 (core: protein prediction from omics) |
| Q09 | 2026-11-08 | PubMed | 1990:2018[dp]; sort=relevance | `(mRNA[tiab] OR transcript*[tiab]) AND ("protein abundance"[tiab] OR "protein level*"[tiab] OR proteome[tiab]) AND predict*[tiab] AND ("machine learning"[tiab] OR "deep learning"[tiab] OR "neural network*"[tiab] OR regression[tiab])` | 195 | 195 | 0 | 5 | 190 | Step 1 S2 (RNA-protein / titer) |
| Q10 | 2026-11-08 | PubMed | 1990:2018[dp]; sort=relevance | `("translation efficiency"[tiab] OR "ribosome profiling"[tiab] OR "protein turnover"[tiab] OR "protein half-life"[tiab]) AND ("protein abundance"[tiab] OR proteome[tiab]) AND predict*[tiab] AND (mRNA[tiab] OR transcript*[tiab])` | 21 | 21 | 0 | 0 | 21 | Step 1 S2 (RNA-protein / titer) |
| Q11 | 2026-11-08 | PubMed | 1990:2018[dp]; sort=relevance | `("CHO cell*"[tiab] OR "Chinese hamster ovary"[tiab]) AND (titer[tiab] OR titre[tiab] OR productivity[tiab] OR "recombinant protein*"[tiab]) AND (transcriptom*[tiab] OR proteom*[tiab] OR "multi-omic*"[tiab] OR metabolom*[tiab]) AND (predict*[tiab] OR "machine learning"[tiab] OR model*[tiab])` | 23 | 23 | 0 | 0 | 23 | Step 1 S2 (RNA-protein / titer) |
| Q12 | 2026-11-08 | PubMed | 1990:2018[dp]; sort=relevance | `("HEK293"[tiab] OR Pichia[tiab] OR "Escherichia coli"[tiab] OR "host cell*"[tiab]) AND ("recombinant protein*"[tiab] OR "protein expression"[tiab] OR titer[tiab]) AND (transcriptom*[tiab] OR proteom*[tiab] OR "multi-omic*"[tiab]) AND ("machine learning"[tiab] OR predict*[tiab])` | 54 | 54 | 0 | 2 | 52 | Step 1 S2 (RNA-protein / titer) |
| Q13 | 2026-11-08 | PubMed | 1990:2018[dp]; sort=relevance | `("protein-to-mRNA"[tiab] OR "mRNA-protein"[tiab] OR "RNA-protein"[tiab]) AND (correlat*[tiab] OR concordan*[tiab]) AND predict*[tiab] AND (omic*[tiab] OR proteom*[tiab])` | 10 | 10 | 0 | 3 | 7 | Step 1 S2 (RNA-protein / titer) |
| Q14 | 2026-11-08 | PubMed | 1990:2018[dp]; sort=relevance | `("active learning"[tiab] OR "Bayesian optimi*"[tiab] OR "closed-loop"[tiab] OR "closed loop"[tiab] OR "design-build-test-learn"[tiab] OR "lab-in-the-loop"[tiab] OR "self-driving"[tiab]) AND ("protein expression"[tiab] OR titer[tiab] OR titre[tiab] OR proteom*[tiab] OR "recombinant protein*"[tiab]) AND (omic*[tiab] OR transcriptom*[tiab] OR proteom*[tiab])` | 18 | 18 | 0 | 0 | 18 | Step 1 S3 (dry-wet loop) |
| Q15 | 2026-11-08 | PubMed | 1990:2018[dp]; sort=relevance | `("active learning"[tiab] OR "Bayesian optimi*"[tiab] OR "design of experiments"[tiab]) AND ("cell culture"[tiab] OR bioprocess[tiab] OR "media"[tiab] OR "cell line"[tiab]) AND (titer[tiab] OR titre[tiab] OR productivity[tiab] OR "protein production"[tiab])` | 28 | 28 | 0 | 0 | 28 | Step 1 S3 (dry-wet loop) |
| Q16 | 2026-11-08 | PubMed | 1990:2018[dp]; sort=relevance | `(omics[tiab] OR proteom*[tiab] OR transcriptom*[tiab]) AND ("iterative"[tiab] OR "sequential"[tiab] OR "experimental feedback"[tiab] OR "model update"[tiab] OR retrain*[tiab]) AND ("protein expression"[tiab] OR "protein abundance"[tiab] OR titer[tiab]) AND ("machine learning"[tiab] OR "deep learning"[tiab])` | 0 | 0 | 0 | 0 | 0 | Step 1 S3 (dry-wet loop) |
| Q17 | 2026-11-08 | PubMed | 1990:2018[dp]; sort=relevance | `(leakage[tiab] OR "data leakage"[tiab]) AND (omics[tiab] OR proteom*[tiab] OR transcriptom*[tiab]) AND ("machine learning"[tiab] OR "deep learning"[tiab])` | 2 | 2 | 0 | 0 | 2 | Step 1 S4 (evaluation pitfalls) |
| Q18 | 2026-11-08 | PubMed | 1990:2018[dp]; sort=relevance | `("deep learning"[tiab] OR "neural network*"[tiab]) AND (linear[tiab] OR "simple baseline*"[tiab] OR "elastic net"[tiab] OR "logistic regression"[tiab]) AND (omics[tiab] OR transcriptom*[tiab] OR proteom*[tiab]) AND (benchmark*[tiab] OR "head-to-head"[tiab] OR "fails to outperform"[tiab] OR "does not outperform"[tiab])` | 1 | 1 | 0 | 0 | 1 | Step 1 S4 (evaluation pitfalls) |
| Q19 | 2026-11-08 | PubMed | 1990:2018[dp]; sort=relevance | `("sample size"[tiab] OR "learning curve*"[tiab] OR "training set size"[tiab]) AND (omics[tiab] OR transcriptom*[tiab] OR proteom*[tiab]) AND ("deep learning"[tiab] OR "machine learning"[tiab])` | 8 | 8 | 0 | 0 | 8 | Step 1 S4 (evaluation pitfalls) |
| Q20 | 2026-11-08 | PubMed | 1990:2018[dp]; sort=relevance | `(review[pt] OR "systematic review"[tiab]) AND (multi-omic*[tiab] OR multiomic*[tiab]) AND (proteom*[tiab]) AND (integrat*[tiab]) AND ("deep learning"[tiab] OR "machine learning"[tiab])` | 2 | 2 | 0 | 1 | 1 | Step 1 S1 (core: protein prediction from omics) |
| Q21 | 2026-11-08 | PubMed | 1990:2026[dp]; sort=relevance | `(sciPENN[tiab] OR "cTP-net"[tiab] OR totalVI[tiab] OR scMM[tiab] OR BABEL[tiab] OR MultiVI[tiab] OR scButterfly[tiab] OR Polarbear[tiab] OR "scMoGNN"[tiab] OR "Seurat v4"[tiab] OR "TotalVI"[tiab] OR "scArches"[tiab] OR "CITE-seq" AND "protein prediction"[tiab])` | 6 | 6 | 4 | 1 | 1 | Step 1 S1 (core: protein prediction from omics) |
| Q22 | 2026-11-08 | PubMed | 1990:2026[dp]; sort=relevance | `("multimodal single-cell"[tiab] AND (benchmark*[tiab] OR challenge[tiab]) AND (prediction[tiab] OR translation[tiab]) AND (ADT[tiab] OR protein*[tiab] OR "surface protein"[tiab]))` | 1 | 1 | 0 | 1 | 0 | Step 1 S1 (core: protein prediction from omics) |
| Q23 | 2026-11-08 | PubMed | 1990:2026[dp]; sort=relevance | `("NeurIPS"[tiab] AND "multimodal single-cell data integration"[tiab]) OR ("modality prediction"[tiab] AND "single-cell"[tiab])` | 3 | 3 | 0 | 1 | 2 | Step 1 S1 (core: protein prediction from omics) |
| Q24 | 2026-11-08 | PubMed | 1990:2026[dp]; sort=relevance | `("CHO"[tiab] OR "Chinese hamster ovary"[tiab]) AND (titer[tiab] OR titre[tiab] OR "specific productivity"[tiab]) AND ("random forest"[tiab] OR "neural network*"[tiab] OR "elastic net"[tiab] OR PLS[tiab] OR "partial least squares"[tiab] OR "support vector"[tiab] OR "machine learning"[tiab])` | 29 | 29 | 6 | 4 | 19 | Step 1 S2 (RNA-protein / titer) |
| Q25 | 2026-11-08 | PubMed | 1990:2026[dp]; sort=relevance | `(proteome[tiab] OR proteom*[tiab]) AND ("predicted from"[tiab] OR "inferred from"[tiab] OR "imputed from") AND (transcriptome[tiab] OR RNA-seq[tiab]) AND ("deep learning"[tiab] OR "neural network*"[tiab] OR "random forest"[tiab] OR "gradient boosting"[tiab] OR "elastic net"[tiab])` | 1 | 1 | 0 | 1 | 0 | Step 1 S2 (RNA-protein / titer) |
| Q26 | 2026-11-08 | PubMed | 1990:2026[dp]; sort=relevance | `(proteom*[tiab] OR "protein level*"[tiab]) AND ("partial least squares"[tiab] OR "canonical correlation"[tiab] OR "elastic net"[tiab] OR "ridge regression"[tiab]) AND ("neural network*"[tiab] OR "deep learning"[tiab] OR "random forest"[tiab] OR "gradient boosting"[tiab]) AND predict*[tiab] AND (multi-omic*[tiab] OR multiomic*[tiab] OR "multiple omics"[tiab] OR "omics layers"[tiab])` | 5 | 5 | 0 | 1 | 4 | Step 1 S1 (core: protein prediction from omics) |
| Q27 | 2026-11-08 | PubMed | 1990:2026[dp]; sort=relevance | `("active learning"[tiab] OR "Bayesian optimi*"[tiab] OR "adaptive experimental design"[tiab]) AND (omics[tiab] OR transcriptom*[tiab] OR proteom*[tiab]) AND (predict*[tiab] OR surrogate[tiab] OR "machine learning"[tiab])` | 27 | 27 | 0 | 7 | 20 | Step 1 S3 (dry-wet loop) |
| Q28 | 2026-11-08 | PubMed | 1990:2026[dp]; sort=relevance | `("lab in the loop"[tiab] OR "lab-in-the-loop"[tiab] OR "autonomous laborator*"[tiab] OR "self-driving lab*"[tiab] OR "iterative experimental"[tiab]) AND (protein[tiab] OR cell[tiab]) AND (omics[tiab] OR transcriptom*[tiab] OR proteom*[tiab] OR "gene expression"[tiab])` | 8 | 8 | 0 | 1 | 7 | Step 1 S3 (dry-wet loop) |
| snowball | 2026-11-08 | EuropePMC | refs+citations | `citation snowball from 26 seeds` | 2939 | 2939 | - | - | 2806 | Step 1 snowball |
| Q29 | 2026-11-08 | PubMed | 1990:2026[dp]; sort=relevance | `("CHO"[tiab] OR "Chinese hamster ovary"[tiab]) AND (transcriptom*[tiab] OR proteom*[tiab] OR multi-omic*[tiab] OR metabolom*[tiab]) AND (predict*[tiab] OR model*[tiab]) AND (productivity[tiab] OR titer[tiab] OR titre[tiab] OR "recombinant protein"[tiab])` | 44 | 44 | 1 | 41 | 2 | Step 1 S2 (RNA-protein / titer) |
| Q30 | 2026-11-08 | PubMed | 1990:2026[dp]; sort=relevance | `(proteogenom*[tiab] OR "CPTAC"[tiab]) AND ("protein abundance"[tiab] OR "protein level*"[tiab]) AND (predict*[tiab] OR imput*[tiab]) AND ("machine learning"[tiab] OR "deep learning"[tiab] OR "random forest"[tiab] OR "neural network*"[tiab] OR "elastic net"[tiab])` | 15 | 15 | 5 | 7 | 3 | Step 1 S2 (RNA-protein / titer) |
| Q31 | 2026-11-08 | PubMed | 1990:2026[dp]; sort=relevance | `("DREAM challenge"[tiab] OR "challenge"[tiab]) AND (proteome[tiab] OR "protein abundance"[tiab]) AND ("predict*"[tiab]) AND (genomic[tiab] OR transcriptomic[tiab] OR "copy number")` | 54 | 54 | 2 | 5 | 47 | Step 1 S2 (RNA-protein / titer) |
| Q32 | 2026-11-08 | PubMed | 1990:2026[dp]; sort=relevance | `("protein expression"[tiab] OR "protein abundance"[tiab]) AND ("mRNA"[tiab] OR "transcript level*"[tiab]) AND (methylation[tiab] OR "copy number"[tiab] OR miRNA[tiab] OR "histone"[tiab] OR "ribosome profiling"[tiab] OR "Ribo-seq"[tiab]) AND (predict*[tiab]) AND (regression[tiab] OR "machine learning"[tiab] OR "neural network*"[tiab])` | 73 | 73 | 1 | 10 | 62 | Step 1 S2 (RNA-protein / titer) |
| Q33 | 2026-11-08 | PubMed | 1990:2026[dp]; sort=relevance | `(yeast[tiab] OR "E. coli"[tiab] OR "Escherichia coli"[tiab] OR "Pichia"[tiab] OR "HEK293"[tiab]) AND ("recombinant protein"[tiab] OR "protein expression"[tiab] OR "protein yield"[tiab]) AND (transcriptom*[tiab] OR proteom*[tiab] OR omics[tiab]) AND ("machine learning"[tiab] OR "predictive model*"[tiab] OR "neural network*"[tiab] OR "random forest"[tiab])` | 9 | 9 | 0 | 5 | 4 | Step 1 S2 (RNA-protein / titer) |
| Q34 | 2026-11-08 | PubMed | 1990:2026[dp]; sort=relevance | `("active learning"[tiab] OR "Bayesian optimi*"[tiab] OR "closed-loop"[tiab] OR "closed loop"[tiab] OR "iterative"[tiab]) AND ("protein expression"[tiab] OR "recombinant protein"[tiab] OR "titer"[tiab] OR "cell line development"[tiab] OR "media optimi*"[tiab]) AND ("machine learning"[tiab] OR "model*"[tiab])` | 85 | 85 | 1 | 10 | 74 | Step 1 S3 (dry-wet loop) |
| Q35 | 2026-11-08 | PubMed | 1990:2026[dp]; sort=relevance | `(Perturb-seq[tiab] OR "perturbation prediction"[tiab] OR "perturbation response"[tiab]) AND (protein[tiab] OR CITE-seq[tiab] OR proteom*[tiab]) AND ("active learning"[tiab] OR "iterative"[tiab] OR "lab in the loop"[tiab] OR "closed-loop"[tiab] OR "experimental design"[tiab])` | 2 | 2 | 0 | 1 | 1 | Step 1 S3 (dry-wet loop) |
| Q36 | 2026-11-08 | PubMed | 1990:2026[dp]; sort=relevance | `("transfer learning"[tiab] OR "fine-tun*"[tiab] OR "domain adaptation"[tiab]) AND (proteom*[tiab] OR "protein abundance"[tiab] OR "protein expression"[tiab]) AND (transcriptom*[tiab] OR "RNA-seq"[tiab] OR "multi-omic*"[tiab]) AND (predict*[tiab])` | 40 | 40 | 2 | 4 | 34 | Step 1 S3 (dry-wet loop) |
| Q37 | 2026-11-08 | PubMed | 1990:2026[dp]; sort=relevance | `("multi-omic*"[tiab] OR multiomic*[tiab]) AND (proteom*[tiab]) AND (predict*[tiab]) AND (benchmark*[tiab] OR "comparison of"[tiab] OR "comparative"[tiab]) AND ("late integration"[tiab] OR "early integration"[tiab] OR "intermediate integration"[tiab] OR "data fusion"[tiab] OR "multi-view"[tiab])` | 0 | 0 | 0 | 0 | 0 | Step 1 S1 (core: protein prediction from omics) |
| Q38 | 2026-11-08 | PubMed | 1990:2026[dp]; sort=relevance | `("data leakage"[tiab] OR "information leakage"[tiab] OR "gene-wise"[tiab] OR "sample-wise"[tiab]) AND (protein[tiab]) AND (mRNA[tiab]) AND (predict*[tiab] OR correlat*[tiab])` | 2 | 2 | 0 | 0 | 2 | Step 1 S4 (evaluation pitfalls) |
| Q39 | 2026-11-09 | PubMed | 1990:2026[dp]; sort=relevance | `("lab-in-the-loop"[tiab] OR "lab in the loop"[tiab] OR "design-build-test-learn"[tiab] OR "DBTL"[tiab]) AND (proteom*[tiab] OR "protein expression"[tiab] OR "protein production"[tiab] OR transcriptom*[tiab])` | 26 | 26 | 0 | 13 | 13 | Step 1 S3 (dry-wet loop) |
| Q40 | 2026-11-09 | PubMed | 1990:2026[dp]; sort=relevance | `("active learning"[tiab] OR "Bayesian optimi*"[tiab] OR "batch acquisition"[tiab]) AND ("single-cell"[tiab] OR "Perturb-seq"[tiab] OR "CITE-seq"[tiab]) AND (protein*[tiab] OR proteom*[tiab] OR omics[tiab])` | 8 | 8 | 1 | 6 | 1 | Step 1 S3 (dry-wet loop) |
| Q41 | 2026-11-09 | PubMed | 1990:2026[dp]; sort=relevance | `("synthetic biology"[tiab] OR "metabolic engineering"[tiab] OR "strain engineering"[tiab]) AND ("machine learning"[tiab]) AND (proteomics[tiab]) AND (transcriptomics[tiab]) AND ("iterative"[tiab] OR "learn cycle"[tiab] OR "DBTL"[tiab])` | 0 | 0 | 0 | 0 | 0 | Step 1 S3 (dry-wet loop) |
| Q42 | 2026-11-09 | PubMed | 1990:2026[dp]; sort=relevance | `("sequential experimental design"[tiab] OR "optimal experimental design"[tiab] OR "adaptive sampling"[tiab]) AND (proteom*[tiab] OR "mass spectrometry"[tiab]) AND (predict*[tiab] OR model*[tiab])` | 5 | 5 | 0 | 0 | 5 | Step 1 S3 (dry-wet loop) |
| Q43 | 2026-11-09 | PubMed | 1990:2026[dp]; sort=relevance | `("proteome"[tiab] OR "protein abundance"[tiab]) AND ("few-shot"[tiab] OR "low-data"[tiab] OR "small sample*"[tiab] OR "limited training"[tiab]) AND ("transfer learning"[tiab] OR "pretrain*"[tiab] OR "foundation model*"[tiab]) AND (transcriptom*[tiab] OR RNA[tiab])` | 0 | 0 | 0 | 0 | 0 | Step 1 S3 (dry-wet loop) |

PubMed totals over 63 executions of 43 query strings: hits 3,752 (summed, not unique), retrieved 2,423, already in KB 81, duplicate of an earlier query 356, new 1,986. Snowball: linked 2,939, new 2,806. Total new rows 4,792.


### Step 1 citation snowball (Europe PMC)

- Script: `scripts/snowball.py search/seeds.txt`. Log: `logs/snowball.log` (file date Nov 8 19:59) and the `snowball` row of `search/search_log.tsv` (date 2026-11-08).
- Method: for each seed PMID, Europe PMC REST `MED/{pmid}/references` and `MED/{pmid}/citations` (backward and forward, one generation, MEDLINE-indexed links only). Every linked PMID not already in the knowledge base or in `search/candidates.jsonl` was added with its abstract. **No "linked to at least 2 seeds" filter was applied.** The log reports 186 records linked to 2 or more seeds, but all 2,806 new records were added (`found_by` = `snow:1` 2,620; `snow:2` 133; `snow:3` 34; `snow:4` 10; `snow:5` 4; `snow:6` 3; `snow:7` 2).
- Seed set (26 PMIDs, `search/seeds.txt`): 25043054 31410451 32005835 33589839 34179082 35474667 36459654 36873621 37798250 39955392 40404617 40640531 40794946 40830833 40856525 40884456 41381900 41676545 41922965 41975483 42072570 42168176 42277023 42336813 42605072 42816645. Of these, 7 are in `search/candidates.jsonl` and 19 are knowledge-base records.
- Seed rule: `handoff/SELECTION_PROTOCOL.md` (line 42) says "Forward/backward citation snowball from the final shortlist". The files do not record which shortlist version gave these 26 seeds, so the seed choice cannot be re-derived. The seed list itself is logged.
- Counts: 2,939 linked PMIDs, 2,806 new.

### Step 1 screening (title and abstract, then full text)

Sources: `handoff/select/funnel.tsv`, `handoff/select/SCORE_SELECT_REPORT.md`, `search/screened.jsonl`, `scripts/score_select.py`.

| Stage | n | Source / note |
|---|---:|---|
| Records identified by PubMed queries (new after removing KB and cross-query duplicates) | 1,986 | sum of `new`, search_log.tsv |
| Records identified by snowball (new) | 2,806 | search_log.tsv |
| Candidate rows | 4,792 | candidates.jsonl |
| Unique search records (1 duplicate PMID, 33065027) | 4,791 | funnel.tsv |
| Knowledge-base (bib) entries added | 313 | funnel.tsv (312 tagged, 1 untagged: gomezuribe2025badass) |
| Rows in union (SELECTION.tsv) | 5,104 | funnel.tsv; KB records had already been removed from the search hits at retrieval |
| Passed the abstract screen (exclude code empty) | 3,088 | funnel.tsv |
| Excluded with a code | 2,015 | sum of codes in funnel.tsv |
| Not tagged | 1 | funnel.tsv |
| Exclusion reasons (over all 5,104 rows) | | X1 protein only as input 677 (+1 X1;X2, +3 X1;X4); X2 no linear or simple comparator 658; X3 no measured omics input 517 (+2 X3;X4); X4 not peer-reviewed 49; X5 (retired code) 7; X7 full text not obtainable and abstract insufficient 101. Code definitions: `handoff/SELECTION_PROTOCOL.md` line 20 |
| Full text assessed | 171 | funnel.tsv |
| Full text read | 117 | funnel.tsv |
| No full text | 54 | funnel.tsv |
| Core before hand-check | 16 | funnel.tsv |
| Strict core (C1-C4) | 15 | funnel.tsv. `scripts/score_select.py` line 262 stops if core != `EXPECTED_CORE = 15` (line 20), so 15 is a guard value |
| Selected by score (cap 40) | 29 | funnel.tsv, SCORE_SELECT_REPORT.md. Superseded by Step 3 |

Screener: one LLM per record (`usage` field in `search/screened.jsonl` names `deepseek-flash`). There was no second screener.

## Step 2: bridge search (PubMed, 17 queries, frozen protocol `handoff/bridge/BRIDGE_PROTOCOL.md`)

Script: `scripts/bridge_fullrun.py` (reads `QUERY_FILE = handoff/bridge/queries/queries_iter5.tsv`). Esearch uses `datetype=pdat`, year slices with `retmax` 10000 per slice and a month-slice fallback above 10,000, so all hits were retrieved. The window is 2015 to run year, except Q1.3 from 2010. **No language filter is present in the executed query or script.** The planned arXiv, OpenAlex, Europe PMC and snowball arms (Q1.10, Q2.8, Q2.9) were **not run** (`handoff/bridge/full/BUILD_NOTES.md`). Known-item capture test, iteration 5: Branch 1 13/14 counted items (93%, miss: Azodi 2019, PMID 31533955), Branch 2 13/13 (`handoff/bridge/queries/known_item_test_iter5.tsv`).

| id | date (retrieval_counts.tsv) | database | window (pdat) | exact query | hits (sum of year slices) | used for |
|---|---|---|---|---|---:|---|
| Q1.1 | 2026-11-09 | PubMed | 2015-2026 | `(proteom* OR "protein abundance" OR "protein expression" OR "surface protein" OR "surface proteins" OR ADT OR "antibody-derived tag" OR "antibody-derived tags" OR CITE-seq OR "Proteomics"[Mesh]) AND (predict* OR imput* OR infer* OR translat*) AND (transcriptom* OR mRNA OR "RNA-seq" OR scRNA-seq OR "single-cell" OR "gene expression") AND (benchmark* OR compar* OR evaluat* OR versus OR baseline* OR outperform* OR "deep learning" OR "machine learning")` | 14,213 | Branch 1: a1 RNA->protein |
| Q1.2 | 2026-11-09 | PubMed | 2015-2026 | `("chromatin accessibility" OR ATAC-seq OR methylation OR epigen*) AND "gene expression" AND (predict* OR infer*) AND (benchmark* OR compar* OR evaluat* OR versus OR baseline*)` | 4,912 | Branch 1: a2 epigenome->expression |
| Q1.3 | 2026-11-09 | PubMed | 2010-2026 | `("genomic prediction" OR "genomic selection" OR "genome-wide prediction" OR "trait prediction" OR "phenotype prediction") AND (GBLUP OR rrBLUP OR "ridge regression" OR BayesB OR "Bayesian alphabet" OR "linear model" OR "linear models") AND ("deep learning" OR "machine learning" OR "neural network" OR "neural networks" OR RKHS OR "reproducing kernel" OR "random forest" OR "Machine Learning"[Mesh] OR nonlinear OR non-linear) AND (compar* OR benchmark* OR evaluat*)` | 303 | Branch 1: a3 genomic prediction |
| Q1.4 | 2026-11-09 | PubMed | 2015-2026 | `(multi-omics OR multiomics OR multimodal OR multi-modal OR "multi-modality" OR "multiple omics") AND (integration OR integrations OR fusion OR predict*) AND (benchmark*[ti] OR "systematic benchmark" OR "comprehensive benchmark" OR ablation OR "early fusion" OR "late fusion") AND ("deep learning" OR "machine learning" OR "neural network" OR algorithm* OR linear OR lasso OR "elastic net" OR "random forest")` | 1,109 | Branch 1: b multi-omics fusion benchmarks |
| Q1.5 | 2026-11-09 | PubMed | 2015-2026 | `("sample size" OR "learning curve" OR "training set size" OR "training size" OR "data size") AND (omics OR transcriptom* OR proteom* OR genom*) AND (predict* OR classif*) AND ("deep learning" OR "neural network" OR "machine learning" OR "Deep Learning"[Mesh] OR "Neural Networks, Computer"[Mesh]) AND (linear OR ridge OR lasso OR "simple model" OR "simple models" OR baseline* OR compar*)` | 158 | Branch 1: c sample size |
| Q1.6 | 2026-11-09 | PubMed | 2015-2026 | `("distribution shift" OR "batch effect" OR "external validation" OR cross-cohort OR "out-of-distribution" OR "cross-dataset" OR "unseen") AND (omics OR transcriptom* OR proteom* OR "single-cell") AND ("machine learning" OR "deep learning" OR "Machine Learning"[Mesh]) AND (linear OR ridge OR lasso OR benchmark* OR compar*)` | 589 | Branch 1: c distribution shift |
| Q1.7 | 2026-11-09 | PubMed | 2015-2026 | `("data leakage" OR "information leakage" OR "information leak" OR leakage OR "train-test" OR "data splitting") AND (omics OR biolog* OR "single-cell" OR genomic* OR proteom* OR transcriptom* OR "gene expression") AND ("cross-validation" OR evaluation OR benchmark* OR performance OR inflat*) AND ("machine learning" OR "deep learning" OR predict* OR "Machine Learning"[Mesh])` | 674 | Branch 1: d leakage |
| Q1.8 | 2026-11-09 | PubMed | 2015-2026 | `("single-cell" OR scRNA-seq OR omics OR proteom* OR transcriptom*) AND (donor OR patient OR pseudoreplicat* OR sample OR individual) AND (split OR held-out OR "cross-validation" OR "data splitting") AND (inflat* OR overestimat* OR overoptimis* OR overoptimiz* OR optimistic OR bias*) AND (predict* OR "machine learning")` | 53 | Branch 1: d split inflation |
| Q1.9 | 2026-11-09 | PubMed | 2015-2026 | `("Chinese hamster ovary" OR CHO) AND (titer OR titre OR productivity OR "protein expression") AND (predict* OR "machine learning" OR regression) AND (omics OR transcriptom* OR proteom* OR metabolom*)` | 181 | Branch 1: e CHO titer |
| Q1.11 | 2026-11-09 | PubMed | 2015-2026 | `(multi-omic* OR "multiple omic*" OR "omics data") AND (trait OR traits OR phenotype OR phenotypes) AND predict* AND (benchmark* OR compar* OR evaluat*) AND ("machine learning" OR linear OR "genomic prediction" OR "genomic selection" OR "Machine Learning"[Mesh])` | 312 | Branch 1: a3/b multi-omics trait prediction |
| Q2.1 | 2026-11-09 | PubMed | 2015-2026 | `("design-build-test-learn" OR DBTL) AND ("machine learning" OR model*) AND (protein OR "cell line" OR strain OR expression)` | 129 | Branch 2: model-guided lab loop |
| Q2.2 | 2026-11-09 | PubMed | 2015-2026 | `"active learning" AND ("machine learning" OR "Bayesian optimization" OR "Gaussian process" OR surrogate OR "Machine Learning"[Mesh]) AND (protein OR enzyme OR "cell culture" OR bioprocess OR medium OR media) AND (round* OR iterat*)` | 95 | Branch 2: model-guided lab loop |
| Q2.3 | 2026-11-09 | PubMed | 2015-2026 | `("Bayesian optimization" OR "Bayesian optimisation") AND ("cell culture" OR media OR medium OR bioprocess OR fermentation OR "protein expression" OR CHO)` | 137 | Branch 2: model-guided lab loop |
| Q2.4 | 2026-11-09 | PubMed | 2015-2026 | `("self-driving lab" OR "self-driving labs" OR "self-driving laboratory" OR "self-driving laboratories" OR "autonomous lab" OR "autonomous laboratory" OR "autonomous laboratories" OR "lab-in-the-loop" OR "closed-loop") AND ("machine learning" OR "Bayesian optimization" OR "active learning" OR surrogate OR "Machine Learning"[Mesh] OR algorithm* OR model* OR autonomous* OR "artificial intelligence") AND (biolog* OR protein OR cell* OR enzyme)` | 2,174 | Branch 2: model-guided lab loop |
| Q2.5 | 2026-11-09 | PubMed | 2015-2026 | `("machine learning-guided" OR "ML-guided" OR "machine-learning-guided" OR "model-guided") AND ("directed evolution" OR "protein engineering" OR "cell culture" OR "cell line") AND (round* OR iterat*)` | 17 | Branch 2: model-guided lab loop |
| Q2.6 | 2026-11-09 | PubMed | 2015-2026 | `(CHO OR "Chinese hamster ovary" OR "mammalian cell") AND (titer OR titre OR productivity OR media) AND ("Bayesian optimization" OR "active learning" OR iterative OR "design of experiments" OR "machine learning" OR "multiple rounds")` | 593 | Branch 2: model-guided lab loop |
| Q2.7 | 2026-11-09 | PubMed | 2015-2026 | `(omics OR transcriptom* OR proteom* OR metabolom*) AND ("active learning" OR "Bayesian optimization" OR "closed-loop" OR iterative) AND ("strain engineering" OR "metabolic engineering" OR "cell line development")` | 35 | Branch 2: model-guided lab loop |


Summed hits: Branch 1 22,504, Branch 2 3,180 (25,684). Unique records after deduplication: Branch 1 19,998 (`handoff/bridge/full/records_b1.jsonl`), Branch 2 2,868 (`records_b2.jsonl`), total **22,866**.

### Step 2 screening and full text

Sources: `handoff/bridge/full_pass2/tier_counts.tsv` (pass 1), `handoff/bridge/full_pass2/{new,prev}/screen_pro_b*.jsonl` (pass 2, counted by script), `handoff/bridge/full_synth/status_counts.tsv` and `included_by_branch_tier_source.tsv` (full text, inclusion; last written 2026-11-10 00:17 per `logs/bridge_synthesis.log`).

| Stage | Branch 1 (new) | Branch 2 (new) | Step-1 pool re-screened ("prev") |
|---|---:|---:|---:|
| Pass 1 screened (DeepSeek flash, title+abstract) | 19,998 | 2,868 | 4,791 |
| Pass 1 exclude | 17,833 | 2,472 | 3,891 |
| Pass 1 context / supporting / core / unclear | 1,703 / 219 / 130 / 113 | 230 / 161 / 4 / 1 | 802 / 38 / 10 / 50 |
| Sent to pass 2 (all non-excluded) | 2,165 | 396 | 573 (overlap with the new retrieval counted under "new"; facts.md gives 973 overlapping records) |
| Pass 2 (DeepSeek pro): core / supporting / unclear / context / exclude / invalid | 170 / 190 / 223 / 1,090 / 490 / 2 | 6 / 165 / 0 / 195 / 30 / 0 | 5 / 18 / 58 / 377 / 115 / 0 |
| Full-text candidates (B1: core+supporting+unclear; B2: core+supporting) | 664 (new + prev) | 171 | (in B1 column) |
| Full text read | 613 | 151 | |
| No open full text | 51 | 20 | |
| Read, tier unclear, excluded by default | 254 | 0 | |
| **Included (read, core or supporting)** | **359** (163 core, 196 supporting; 338 new, 21 prev) | **151** (5 core, 146 supporting) | |

Pass-1 total screened 27,657 (19,998 + 2,868 + 4,791). Only 3,134 records (2,165 + 396 + 573) received the second, stricter screen. Pass-1 sensitivity on the dry-run reference sets, pooled: 14/17 = 82% (flash), below the 90% criterion; accepted by the user (`BRIDGE_PROTOCOL.md` DEV-8; `handoff/bridge/dryrun3/RESULT.md`).

**Use downstream: none for the final evidence set.** The 359 + 151 bridge records are not inputs to `handoff/inventory/shortlist155.json` (see the shortlist rule below). The stale counts 295 / 83 in `handoff/bridge/report/facts.md` predate the last synthesis run.

## Step 3: replan search (PubMed, 6 queries, 2026-11-10)

Run inline in the session (no repo script). It used NCBI esearch with `retmax=500` and **no date filter** (all hit counts were below 500, so every hit was retrieved). "New" means not already in `search/candidates.jsonl`. IDs are saved in `handoff/replan/search2_ids.json`, and the records (title, abstract, year) in `search2/candidates2.jsonl` (136 lines).

| id | date | database | exact query | hits | new vs Step 1 | used for |
|---|---|---|---|---:|---:|---|
| sc_adt | 2026-11-10 | PubMed | `("CITE-seq"[tiab] OR "surface protein"[tiab] OR "ADT"[tiab] OR "protein abundance"[tiab]) AND ("single-cell"[tiab]) AND (predict*[ti] OR imputation[tiab] OR "cross-modal"[tiab] OR translation[ti]) AND ("RNA"[tiab] OR transcriptom*[tiab])` | 45 | 29 | Step 3 shortlist pool (single-cell ADT prediction) |
| sc_bench | 2026-11-10 | PubMed | `(benchmark*[ti] OR comparison[ti] OR evaluat*[ti]) AND ("CITE-seq"[tiab] OR "surface protein"[tiab]) AND (predict*[tiab] OR imputation[tiab])` | 24 | 24 | Step 3 shortlist pool (single-cell benchmarks) |
| bulk_rna2prot | 2026-11-10 | PubMed | `("protein abundance"[tiab] OR proteome[tiab]) AND (predict*[ti]) AND (mRNA[tiab] OR transcriptom*[tiab]) AND ("machine learning"[tiab] OR "deep learning"[tiab] OR "regression"[tiab])` | 60 | 21 | Step 3 shortlist pool (bulk RNA to protein) |
| cptac_dream | 2026-11-10 | PubMed | `("DREAM"[tiab] OR "CPTAC"[tiab]) AND (protein[tiab]) AND (predict*[ti] OR inference[tiab]) AND (mRNA[tiab] OR "copy number"[tiab])` | 25 | 13 | Step 3 shortlist pool (CPTAC/DREAM) |
| multimodal_challenge | 2026-11-10 | PubMed | `("multimodal single-cell data integration"[tiab] OR "NeurIPS 2021"[tiab] OR "Open Problems"[tiab]) AND (protein[tiab] OR ADT[tiab] OR CITE-seq[tiab])` | 46 | 46 | Step 3 shortlist pool (NeurIPS 2021 challenge) |
| sc_linear_vs_dl | 2026-11-10 | PubMed | `(linear[tiab] OR "ridge"[tiab] OR "elastic net"[tiab]) AND ("deep learning"[tiab] OR "neural network"[tiab]) AND ("protein"[tiab]) AND ("single-cell"[tiab] OR "CITE-seq"[tiab])` | 14 | 8 | Step 3 shortlist pool (single-cell linear vs deep) |

Sums: 214 hits, 141 new (not unique), **136 new unique records**.

## Step 3: the 155-paper shortlist rule (reconstructed and reproduced)

The rule **is** in the files. It is not in a repo script, but it is recorded in the screening provenance log (2026-11-10T07:52:38Z), and it reproduces the file exactly:

1. **Tagging pool A (359 records):** rows of `search/screened.jsonl` (Step 1, 4,792 rows) with `c2` (protein-level target) = `yes` or `unclear`, `is_review` != `yes`, and `model_class` != `review` (`scripts/replan_tag.py`, lines 12-13). Reproduced: 359.
2. **Tagging pool B (136 records):** all Step 3 replan records with an abstract (`replan_tag.py --cand2`).
3. **Tagging:** one LLM (secondary LLM screening wrapper via `SCREENING_API_CMD`) tagged each record from title and abstract into a fixed schema. Outputs: `handoff/replan/tag_all.jsonl` (359), `handoff/replan/tag_search2.jsonl` (136). Logs: `logs/replan_tag.log` (24 dry-run + 335), `logs/replan_tag2.log` (136).
4. **Shortlist filter:** `target_is_protein_abundance == "yes"` AND `data_type` in {`bulk`, `single_cell`, `both`}.
   - Step 4a gives 170 records (157 from A, 13 from B). Step 4b removes 15 (data type `other` 11, `not_stated` 4: mostly reporter or sequence-to-expression studies in E. coli or yeast).

**Reproduction test** (this appendix, `python3` over the two tag files): 155 selected, **155/155 citekeys match `shortlist155.json` (100%), 0 extra, 0 missing**, and all 155 JSON records are field-for-field identical to the tag records. Composition: 142 from Step 1 (88 query, 54 snowball), 13 from Step 3. Data type: bulk 113, single-cell 37, both 5.

Note for the paper: the shortlist re-admitted Step 1 records that had an abstract-screen exclusion code (X2 95, X3 29, X7 6, X4 4; 8 had passed), because the replan dropped the "linear comparator present" requirement. The 313 knowledge-base records and the Step 2 bridge records were not in the tagging pool.

One sentence usable in the paper: *"The shortlist comprised all records from the first search and a targeted replan search whose title and abstract an LLM tagged as predicting protein abundance (target_is_protein_abundance = yes) in bulk, single-cell or both data types (155 of 495 tagged records); re-running this filter on the saved tag files reproduces all 155 records."*

## Step 3: full-text inventory

Sources: `handoff/inventory/out/*.json` (129 files), `handoff/inventory/fetch_ledger.tsv`, project history log.

| Stage | n |
|---|---:|
| Shortlisted | 155 |
| Full text obtained and read into the schema | 129 |
| Not read (155 − 129; reason per paper only partly logged in fetch_ledger.tsv, 30 rows) | 26 |
| Relevant: yes | 32 |
| Relevant: partly | 54 (53 under the key `value`, 1 under the key `answer`: 35158998) |
| Not relevant | 43 |
| Relevant (yes + partly) by data type | bulk 50, single-cell 34, both 2 |

## Draft v5 section 4: check of every count against the files

| Draft v5 statement | Files | Verdict |
|---|---|---|
| 43 PubMed queries Q01-Q43 on 2026-11-08 and 2026-11-09 | search_log.tsv: Q01-Q38 on 11-08, Q39-Q43 on 11-09; 63 executions (Q01-Q20 run in two date windows) | Consistent (add "63 executions") |
| limited to 1990-2026 | 2019:2026 + 1990:2018 for Q01-Q20; 1990:2026 for Q21-Q43 | Consistent |
| Four queries capped at 200 | Q01, Q06, Q09, Q20; 1,329 hits not retrieved | Consistent |
| 4,791 unique candidates; +313 KB = 5,104 rows | funnel.tsv | Consistent |
| 312 KB tagged (1 never tagged) | funnel.tsv | Consistent |
| 3,088 passed, 2,015 excluded | funnel.tsv (3,088 + 2,015 + 1 untagged = 5,104) | Consistent |
| 171 assessed in full text, 117 read, 15 core, guard | funnel.tsv; score_select.py lines 20, 262 | Consistent |
| citation snowball (26 seeds, 2,806 new records) | snowball.log, seeds.txt | Consistent. Seed-choice rule not logged |
| Step 2 retrieved 22,866 PubMed records | records_b1 19,998 + records_b2 2,868 | Consistent |
| "All records received a fast first screen and a stricter re-screen" | Pass 2 ran only on the 3,134 records not excluded at pass 1 (2,165 + 396 + 573); pass 1 covered 27,657 incl. the re-screened Step-1 pool | **Contradicted**: only non-excluded records were re-screened |
| pilot check 14 of 17 (82%) below 90% | dryrun3/RESULT.md, DEV-8 | Consistent |
| 359 Branch 1 and 151 Branch 2 included | full_synth (run 2026-11-10 00:17) | Consistent (facts.md 295/83 is stale) |
| "The second search was English-only" (and line 297 "English only in the second search") | No language filter in bridge_fullrun.py or the queries; English-only is a protocol statement (BRIDGE_PROTOCOL §3.4), not implemented at retrieval | **Not supported by the run**: say "no language filter was applied at retrieval" |
| "Queries ran on PubMed only" | True for queries; but the Step 3 replan search (6 PubMed queries, 136 new records, 13 of the 155) is **missing from section 4** | **Omission**: add the replan search |
| A shortlist of 155 ... "its exact rule was not logged" | Rule reproduced 155/155 from tag_all.jsonl + tag_search2.jsonl (see above) | **Contradicted**: the rule is recoverable and reproducible |
| 129 read, 26 not read | 129 files in inventory/out; 155 − 129 = 26 | Consistent |
| 86 relevant (32 fully, 54 partly), 43 not | 32 yes, 53 partly (`value`) + 1 partly (`answer`, 35158998), 43 no | Consistent (one record uses a different JSON key) |
| 50 bulk, 34 single-cell, 2 both | recomputed | Consistent |
| "The 155 papers with a protein-level target" | Filter also required data type bulk/single-cell/both (15 protein-target records dropped) | Incomplete wording |

Step 2 Branch 1/2 feed into the final set: **no.** Section 4 can drop the Step 2 description to one sentence, for example "A broader search of adjacent prediction domains and model-guided experiments (22,866 PubMed records, protocol in Appendix) informed the discussion but did not contribute records to the evidence base." Check first that sections 5-6 do not rely on bridge counts; the PMID check found no bridge-only PMID in the draft.
