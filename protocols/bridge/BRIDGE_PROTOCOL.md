# BRIDGE-SEARCH PROTOCOL: FROZEN 2026-11-09

**FROZEN 2026-11-09** (from REV3). Fixed before any bridge-search record is screened for eligibility. Every later change goes in the deviation log (§14) with date and reason.

Freeze basis:
- Known-item test passed (§4.3): Branch 1 13/14 = 93%, Branch 2 13/13 = 100%, iteration 5 (`queries/queries_iter5.tsv`, `queries/known_item_test_iter5.tsv`).
- Two methods-referee passes done (`referee_critique.md`, `referee_pass2.md`).
- User approved the freeze (message 2026-11-09 "go, freeze REV3 and prepare the dry run").
- Previous-pool check: secondary reference LLM as proxy reference on 40 flash-excludes, 0 core/supporting missed (`prevpool/RESULT.md`); user-approved deviation DEV-1.
- Overall-RoB rules (§7A): kept as proposed; revisit only if the search yields too few usable papers (user, 2026-11-09).
- Certainty levels (§9.5): NOT yet confirmed; user will decide after the RoB rule is seen working on real papers. No synthesis step uses §9.5 before that decision.
- OSF registration: PREPARED-NOT-SUBMITTED; needs the user's explicit yes before the full run.

Earlier history of this document (REV1, REV2, REV3 notes) follows unchanged.

## 1. Purpose
Per RESTRUCTURE (STATE.md), the following are background: the 15 core papers, the readings, recount v2 and the A–D results in `docs/CLOSING_THE_GAP.md`. They establish the gap.

This protocol defines a **new targeted search** that forms the review body. It runs **before** any hypothesis is fixed and **before** benchmark E. H1–H5 and the working hypothesis stay PRELIMINARY LEADS. They are not used as inclusion criteria. They are also withheld from screening, extraction and synthesis prompts (§9A) [R11].

The search has two branches. "Arm" keeps its existing meaning (linear vs non-linear arms).
- **BRANCH 1**: bridging evidence on linear vs non-linear models.
- **BRANCH 2**: the dry-wet loop (main section S3).

Model classes follow TWO_ARM_PROTOCOL.md §3 without change:
- Kernel ridge is non-linear.
- Seurat-type anchor mapping is a non-parametric pipeline.
- GBLUP and the Bayesian marker models (affine in markers) are linear [D6].
- RKHS with a non-linear kernel is non-linear [D6].
- RKHS with a linear kernel is equivalent to GBLUP and is therefore linear [D6].
- Kernel type is an extraction field (§7) [D6].

## 2. Review questions (PICO-like)
**Branch 1.** In quantitative prediction tasks belonging to the **eligible task families listed in §2.1** [R1], how does a linear estimator (I) compare with a non-linear estimator (C) on the same held-out split (O: stated metric and unit)? Which conditions move the difference: n, p, n/p, noise, shift, split unit, leakage?

**Branch 2.** In wet-lab studies where measured results are fed back to a model over one or more iterations, what model types are used (I/C)?
- P: protein expression, cell lines, media, bioprocess.
- O: how performance changes round by round or between model types.
- Also recorded: what data, including omics readouts, is returned to the model.

### 2.1 Eligible task families, Branch 1 (closed list) [R1]

| Code | Family | Definition |
|---|---|---|
| a1 | RNA → protein | Bulk or single-cell transcriptome → protein abundance or ADT/surface protein. Includes CITE-seq imputation and cross-modality protein prediction. |
| a2 | Epigenome → expression | Chromatin accessibility or DNA methylation → gene expression. |
| a3 | Genotype → phenotype | Genomic prediction or selection of quantitative traits. |
| b | Multi-omics fusion | ≥2 molecular layers fused to predict any outcome. Classification is allowed in b only, flagged, and synthesised in a separate panel [D5]. |
| c | Regime studies | n, p, noise or distribution shift is varied, with both classes evaluated, on an omics prediction task in a1–a3, b or e. |
| d | Leakage and inflation | Quantifies performance inflation from split unit, leakage or feature selection outside folds, per model class, on omics data. |
| e | Titre from omics | CHO or other production-cell titre or productivity predicted from omics layers. Treated as protein prediction and Core-eligible under the a-rule [D1]. |

**Explicitly out of Branch 1 scope** [R1]:
- image inputs (histology, microscopy);
- sequence-only inputs (DNA or protein sequence → property, with no omics measurement layer);
- clinical-tabular inputs without a molecular layer;
- text or EHR inputs;
- tasks with a non-quantitative outcome, except in family b [D5].

**"Neighbouring task"** (Supporting tier, §5) means any listed family other than a1 [R1]. Unlisted tasks are not neighbouring. They are excluded from Branch 1, or classed as Context if they are methodological commentary on families a–e. Families cannot be added after retrieval. Any addition is a logged deviation.

## 3. Sources and date window

### 3.1 Databases [R3]
- **PubMed** (primary). Uses MeSH where it exists (§4) [R2].
- **Europe PMC.** Includes bioRxiv and medRxiv. Preprints are labelled.
- **arXiv: all Branch 1 targets (a1–e)** and Branch 2 [R3]. Previously Branch 1c only.
- **OpenAlex** as the general scholarly index. It covers conference proceedings (NeurIPS, ICML, MLCB, RECOMB) and OpenReview-linked records that PubMed does not index [R3].
  - It is searched with the same concept blocks as §4, adapted to its syntax.
  - Every string and its hit count is logged.
  - Semantic Scholar is the named fallback if the OpenAlex search API cannot express the blocks. The switch is logged.
- **Snowball.** Backward and forward via OpenAlex from core includes, per the batch schedule in §8 [R6].
  - **Snowballing has no date limit** [U-c]. The §3.2 window applies to database queries only. This lets, for example, the 2008–2014 RKHS-vs-GBLUP literature enter via B2/B4.
- **Limitations.** Remaining uncovered sources (e.g. proceedings not indexed by OpenAlex, OpenReview-only submissions) are named in the PRISMA limitations, with a justification [R3].

### 3.2 Date window [D2]
- Default: 2015-01-01 to the run date. Rationale, recorded per the D2 verdict: the deep-learning era, during which non-linear omics models became routine baselines.
- Family a3 (genomic prediction): from 2010-01-01.
- Snowball records (B2, B4) are not date-limited [U-c].
- Run date and exact window are logged per query.

### 3.3 Deduplication
- **Record level.** Deduplicate across databases and against the existing pool (`search/screened.jsonl`).
- **Study level** [R3]. A preprint and its journal version are **one study**.
  - The journal version is preferred for extraction.
  - Both IDs (DOI, PMID, arXiv or bioRxiv ID) are recorded.
  - Any discrepancy in results between versions is noted in extraction.
- Earlier screening verdicts are not reused.
- **Previous pool** [R12, D9]. The existing 4,773-record pool is re-screened through the **identical pipeline** (pass 1, pass 2, agreement sample, full text; §6). It appears in each PRISMA flow as a separate source, "records from previous search". Records overlapping new retrieval are counted once and attributed to the new search, with the overlap reported.

### 3.4 Language and abstracts [R12]
- **English only.** Kept, and reported as a limitation together with the count of non-English records excluded.
- **Records without abstract are not excluded at search stage.** They go to a title screen under the branch prompt. If plausible (any tier other than exclude), they go to full text.

## 4. Queries: ALL UNVERIFIED

Syntax, hit counts and recall are not yet tested. Every query below remains UNVERIFIED until the known-item test (§4.3) has run and its result is logged [R2].

### 4.1 Rules [R2]
- **Block structure (the AND-combination of concept blocks) is fixed at freeze** [P2-3].
  - OR-lists within a block may be extended after freeze **only by B3** (§8.1), under its pre-specified rule.
  - Per-database changes are otherwise syntax adaptations only.
  - Each adaptation or B3 extension is logged in `queries/*.tsv` with the full string, database, date and hit count (PRISMA-S style).
- **Wildcards inside phrases** (e.g. `"information leak*"`, `"self-driving lab*"`) are not relied on in PubMed. They are replaced by explicit phrase variants below. The PubMed behaviour of the original forms is tested and the result logged.
- MeSH terms used: `"Machine Learning"[Mesh]`, `"Deep Learning"[Mesh]`, `"Linear Models"[Mesh]`, `"Proteomics"[Mesh]`, `"Neural Networks, Computer"[Mesh]`. They are combined with free text, never used alone.

Shorthand used below (expanded in full in `queries/*.tsv`):
- **ML block** = `("machine learning" OR "deep learning" OR "neural network" OR "neural networks" OR "random forest" OR "gradient boosting" OR boosting OR XGBoost OR "Machine Learning"[Mesh] OR "Deep Learning"[Mesh] OR "Neural Networks, Computer"[Mesh])`
- **LIN block** = `(linear OR ridge OR lasso OR "elastic net" OR "partial least squares" OR PLS OR "Linear Models"[Mesh])`

### 4.2 Corrected query strings

**Branch 1**

| ID | Target | Query (UNVERIFIED) |
|---|---|---|
| Q1.1 [R2] | a1 | (proteom* OR "protein abundance" OR "protein expression" OR "surface protein" OR "surface proteins" OR ADT OR "antibody-derived tag" OR "antibody-derived tags" OR CITE-seq OR "Proteomics"[Mesh]) AND (predict* OR imput* OR infer* OR translat*) AND (transcriptom* OR mRNA OR "RNA-seq" OR scRNA-seq OR "single-cell" OR "gene expression") AND (benchmark* OR compar* OR evaluat* OR versus OR baseline* OR outperform* OR "deep learning" OR "machine learning") |
| Q1.2 | a2 | ("chromatin accessibility" OR ATAC-seq OR methylation OR epigen*) AND "gene expression" AND (predict* OR infer*) AND (benchmark* OR compar* OR evaluat* OR versus OR baseline*) |
| Q1.3 [R2] | a3 | ("genomic prediction" OR "genomic selection" OR "genome-wide prediction" OR "trait prediction" OR "phenotype prediction") AND (GBLUP OR rrBLUP OR "ridge regression" OR BayesB OR "Bayesian alphabet" OR "linear model" OR "linear models") AND ("deep learning" OR "machine learning" OR "neural network" OR "neural networks" OR RKHS OR "reproducing kernel" OR "random forest" OR "Machine Learning"[Mesh] OR nonlinear OR non-linear) AND (compar* OR benchmark* OR evaluat*) |
| Q1.4 | b | (multi-omics OR multiomics OR multimodal OR multi-modal OR "multi-modality" OR "multiple omics") AND (integration OR integrations OR fusion OR predict*) AND (benchmark*[ti] OR "systematic benchmark" OR "comprehensive benchmark" OR ablation OR "early fusion" OR "late fusion") AND ("deep learning" OR "machine learning" OR "neural network" OR algorithm* OR linear OR lasso OR "elastic net" OR "random forest") |
| Q1.5 | c | ("sample size" OR "learning curve" OR "training set size" OR "training size" OR "data size") AND (omics OR transcriptom* OR proteom* OR genom*) AND (predict* OR classif*) AND ("deep learning" OR "neural network" OR "machine learning" OR "Deep Learning"[Mesh] OR "Neural Networks, Computer"[Mesh]) AND (linear OR ridge OR lasso OR "simple model" OR "simple models" OR baseline* OR compar*) |
| Q1.6 | c | ("distribution shift" OR "batch effect" OR "external validation" OR cross-cohort OR "out-of-distribution" OR "cross-dataset" OR "unseen") AND (omics OR transcriptom* OR proteom* OR "single-cell") AND ("machine learning" OR "deep learning" OR "Machine Learning"[Mesh]) AND (linear OR ridge OR lasso OR benchmark* OR compar*) |
| Q1.7 [R2] | d | ("data leakage" OR "information leakage" OR "information leak" OR leakage OR "train-test" OR "data splitting") AND (omics OR biolog* OR "single-cell" OR genomic* OR proteom* OR transcriptom* OR "gene expression") AND ("cross-validation" OR evaluation OR benchmark* OR performance OR inflat*) AND ("machine learning" OR "deep learning" OR predict* OR "Machine Learning"[Mesh]) |
| Q1.8 | d | ("single-cell" OR scRNA-seq OR omics OR proteom* OR transcriptom*) AND (donor OR patient OR pseudoreplicat* OR sample OR individual) AND (split OR held-out OR "cross-validation" OR "data splitting") AND (inflat* OR overestimat* OR overoptimis* OR overoptimiz* OR optimistic OR bias*) AND (predict* OR "machine learning") |
| Q1.9 | e [D1] | ("Chinese hamster ovary" OR CHO) AND (titer OR titre OR productivity OR "protein expression") AND (predict* OR "machine learning" OR regression) AND (omics OR transcriptom* OR proteom* OR metabolom*) |
| Q1.11 | a3/b | (multi-omic* OR "multiple omic*" OR "omics data") AND (trait OR traits OR phenotype OR phenotypes) AND predict* AND (benchmark* OR compar* OR evaluat*) AND ("machine learning" OR linear OR "genomic prediction" OR "genomic selection" OR "Machine Learning"[Mesh]) |
| Q1.10 [R3] | a1–e | arXiv and OpenAlex adaptations of Q1.1–Q1.9 concept blocks (MeSH dropped, free text kept), one logged string per source per query |

**Branch 2**

| ID | Query (UNVERIFIED) |
|---|---|
| Q2.1 | ("design-build-test-learn" OR DBTL) AND ("machine learning" OR model*) AND (protein OR "cell line" OR strain OR expression) |
| Q2.2 [R2] | active learning AND ("machine learning" OR "Bayesian optimization" OR "Gaussian process" OR surrogate OR "Machine Learning"[Mesh]) AND (protein OR enzyme OR "cell culture" OR bioprocess OR medium OR media) AND (round* OR iterat*) |
| Q2.3 | ("Bayesian optimization" OR "Bayesian optimisation") AND ("cell culture" OR media OR medium OR bioprocess OR fermentation OR "protein expression" OR CHO) |
| Q2.4 [R2] | ("self-driving lab" OR "self-driving labs" OR "self-driving laboratory" OR "self-driving laboratories" OR "autonomous lab" OR "autonomous laboratory" OR "autonomous laboratories" OR "lab-in-the-loop" OR "closed-loop") AND ("machine learning" OR "Bayesian optimization" OR "active learning" OR surrogate OR "Machine Learning"[Mesh] OR algorithm* OR model* OR autonomous* OR "artificial intelligence") AND (biolog* OR protein OR cell* OR enzyme) |
| Q2.5 | ("machine learning-guided" OR "ML-guided" OR "machine-learning-guided" OR "model-guided") AND ("directed evolution" OR "protein engineering" OR "cell culture" OR "cell line") AND (round* OR iterat*) |
| Q2.6 | (CHO OR "Chinese hamster ovary" OR "mammalian cell") AND (titer OR titre OR productivity OR media) AND ("Bayesian optimization" OR "active learning" OR iterative OR "design of experiments" OR "machine learning" OR "multiple rounds") |
| Q2.7 | (omics OR transcriptom* OR proteom* OR metabolom*) AND ("active learning" OR "Bayesian optimization" OR "closed-loop" OR iterative) AND ("strain engineering" OR "metabolic engineering" OR "cell line development") |
| Q2.8 | arXiv: ("self-driving laboratory" OR "self-driving laboratories" OR "Bayesian optimization") AND (wet-lab OR protein OR "cell culture") |
| Q2.9 [R3] | OpenAlex adaptations of Q2.1–Q2.7 concept blocks, logged |

Snowball seed for Branch 2: richter2025mlcho, the only loop paper in the current set.


**REV3 note (2026-11-09):** Q1.1-Q1.9 and Q2.1-Q2.7 above are the iteration-5 strings from `queries/queries_iter5.tsv` (capture test: Branch 1 13/14 = 93%, Branch 2 13/13 = 100%; miss: Azodi 2019). Rationale: linear/non-linear is decided at screening, not retrieval (block diagnosis, `scripts/bridge_block_diag.py`). Q1.11 (multi-omics trait prediction) added. Retrieval must page through ALL PubMed IDs (retmax 10000 per page; Q1.1 returns ~17,800). Iterations logged in `queries/known_item_test_*.tsv`.

### 4.3 Known-item (capture) test, required before freeze [R2]
1. **List the known items first.** Write the known-item set into `queries/known_items.tsv` before any query is run, with IDs and the expected task family or loop type.
   - **Branch 1:** Li 2025, Hu 2024, Njume 2026, Ahlmann 2025, Bernett 2024, plus ≥5 others from the reading set, named in the file.
   - **Branch 2:** richter2025mlcho plus ≥5 relevant records found by hand, named in the file.
2. **Run and log.** Run every query in every database and log the hit counts.
3. **Check capture.** Check whether each known item is retrieved by the union of that branch's queries.
4. **Target: ≥90% capture per branch.**
   - Below target: revise the vocabulary (concept blocks may still change at this stage, because the protocol is not frozen) and re-run.
   - Each iteration is logged in `queries/known_item_test.tsv`.
5. **Precision.** Record hit counts per query. If a query's volume is dominated by off-topic records on a title inspection, revise it before freeze. Off-topic examples: membrane leakage, pedagogy, glucose control.
6. **After the test.** Queries lose the UNVERIFIED label only after the test passes. The pass is recorded with its date.

## 5. Inclusion: tiers

**Exclusion (both branches):**
- Branch 1: no held-out evaluation. Branch 2: no real wet-lab data returned to a model.
- No molecular, genotype or process input.
- Task outside §2.1 families (Branch 1) [R1].
- Retracted.
- Not in English. Counted and reported as a limitation [R12].
- *Removed:* "no abstract" is no longer an exclusion criterion. Such records follow §3.4 [R12].

**Branch 1 tiers**

| Tier | Rule |
|---|---|
| Core | ≥1 linear and ≥1 non-linear estimator on the same held-out split, AND task family a1, a2, a3, **e** [D1, R1] (quantitative), b (fusion; classification flagged, D5), or c (n, p, noise or shift varied with both classes). Or d: a study quantifying inflation per model class. |
| Supporting | Meets Core except **exactly one** of: (i) the linear baseline is untuned or default; (ii) the split unit is unclear; (iii) the paper is a review or meta-analysis of such comparisons [P2-2]. Family e papers are tiered by the same rules as a1–a3. A family e paper meeting Core rules is **Core** [R1, D1]. |
| Context | Single model class, mechanism, pitfall commentary without numbers, or perspectives, within families a–e. |

*[P2-2] The former criterion (iii), "comparison only on a neighbouring task", is deleted. It was circular and contradicted Core. The closed family list (§2.1) makes it redundant.*

**Preprints** [D10]: included and labelled. A synthesis grouping whose only low-RoB Core rows are preprints is labelled "preprint-only Core evidence". No claim rests on such a grouping without that label.

**Branch 2 tiers** (deliberately not C1–C4)

Inclusion unit: one iteration, meaning model → proposed experiments → real wet-lab measurement → model refit or update with those data.

| Tier | Rule |
|---|---|
| Core | ≥2 completed iterations with real data in protein expression, cell line, media or bioprocess, AND either a comparison of model types or round-by-round performance |
| Supporting | ≥1 real iteration in those domains without a comparison; or real loops in other biological domains (strain or metabolic engineering, enzymes) with a comparison; or sequence-design loops whose readout is expression or titre [D3] |
| Context | Retrospective or simulated loops on existing data (flagged as input for E) [D4]; SDL platform or hardware papers without a loop result; reviews; sequence-design loops with other readouts [D3] |

One-shot DoE with no model update is excluded.

## 6. Screening design
1. **Pass 1.** DeepSeek flash screens title + abstract with a branch-specific prompt. Title-only records follow §3.4 [R12].
   - Output is JSON: tier guess (core / supporting / context / exclude / unclear), §2.1 family code, criterion tags and a supporting quote.
   - Previous-pool records are screened with both branch prompts and included under either [R12, D9].
2. **Pass 2.** DeepSeek pro re-screens every record that is unclear, flash-core or has malformed output. Pro is blind to the flash verdict [R4].
   - **Stratum re-screen trigger** [R5]: if ≥1 human-core record in the agreement sample (step 4) falls in the flash-exclude stratum or the flash-context stratum, pro re-screens **that entire stratum** for that branch and source.
   - The trigger, the action and the resulting additions are logged.
   - The cost of this contingency is part of the §11 projection [R5].
3. **Full text.** Pro reads the Core and Supporting shortlist in full.
   - Chrome rules apply: fresh tab, never bypass a captcha.
   - Unobtainable texts are logged and not guessed.
4. **Agreement sample, human reference standard** [R4, D7].
   - **Timing and draw.** Drawn from the **full-run pass-1 output**, after pass 1 completes. Seeded random draw, with the seed logged.
   - **Size and strata.** 50 records per branch, stratified across **all** flash verdicts (exclude, context, supporting, core, unclear), with ≥25 flash-excludes per branch.
   - **Previous-pool sample** [R12]. The previous-pool source receives its own sample of the same design. Proposed: 50 records, ≥25 flash-excludes. Size to be confirmed by the user before freeze.
   - **Exclusions from the sample.** No overlap with dry-run records. Records screened under a revised prompt during the dry run are also excluded.
   - **Blinding.** The human screens all sampled title/abstracts **blind to LLM output** and is the reference standard. Pro screens the same records blind to flash.
     - **Presentation** [P2-6]: sampled records are shuffled across strata with a logged seed and presented without stratum labels.
     - The stratum (flash verdict) is re-attached only after the human verdicts are filed.
   - **Report separately:**
     - flash-vs-human raw agreement and Cohen's kappa;
     - pro-vs-human raw agreement and Cohen's kappa;
     - flash sensitivity vs human on human-includes (core + supporting);
     - false negatives among flash-excludes and flash-context, with the rule-of-three upper bound computed on the **human-referenced** n.
   - **Thresholds (a priori)** [R4]:
     - binary include (core + supporting) vs not, kappa ≥0.6;
     - flash sensitivity vs human ≥90%.
   - **If either threshold fails:** revise the prompts, log a deviation, re-run pass 1, and draw a **fresh** sample with no overlap.
   - **Reporting language.** LLM-vs-LLM agreement is reported only as consistency, never as validation.
5. **Quotes.** All quotes are substring-verified by script.

## 7. Extraction (one row per paper per compared pair; `extraction_branch{1,2}.tsv`)

### 7.1 Who extracts [R8]
- **Extraction is done by DeepSeek pro**, replacing flash.
- Every class label carries a **verbatim quote**, substring-verified.
- Human verification covers the dry-run rows (§10, PASS 6) and the RoB sample (§7A).

### 7.2 Pre-specified selection rules [R8]
- **Metric choice when several are reported:** the authors' stated primary metric, else the first metric in the abstract, else the first metric in the main results table. All other metrics are listed in a free field.
- **Models compared when several per class:** the best-performing model of each class **as reported by the authors** on the selected metric and split. All other models are listed with their class.
- **Split choice when several:** the most stringent group-level held-out split reported (external > cohort/donor/batch/environment > random). Other splits are listed.

### 7.3 Fields, both branches
- §2.1 family code [R1] and branch target.
- Input layers at train and at test (two-axis).
- Target, and whether the target is in the input.
- Estimators **by class** (linear / non-linear / non-parametric pipeline, per TWO_ARM §3), each with a quote.
- **Kernel type** for kernel or RKHS models [D6].
- n samples, p features, n/p.
- Tuning per class (equal budget y / n / not stated); linear baseline tuned (y / n / not stated).
- Split unit (cell / donor / batch / cohort / environment / round).
- Feature selection inside folds (y / n / not stated).
- Metric and unit; uncertainty reported (type); repeats or seeds; external or shifted test (y/n).
- Result per class as reported (no recomputation).
- Self-benchmark or developer of the non-linear method (y/n).
- Code and data availability.
- Preprint / journal / both, with IDs [R3].
- Classification outcome flag [D5].
- **"Other moderator reported"**: free text [R11].

### 7.4 Branch 2 additional fields
- Number of rounds and experiments per round.
- Initial design size.
- Surrogate model family and class.
- Acquisition or selection rule.
- Per-round metric.
- Readout type (titre, or which omics layers).
- Real vs simulated.
- Model-type comparison (y/n).
- Random or baseline-selection control (y/n).
- All rounds reported (y/n).

"Not stated" is recorded explicitly.

## 7A. Risk of bias / quality appraisal (NEW) [R9]
Items are converted from CLOSING_THE_GAP §5 items 1–7, plus developer bias. Each item is rated **low / high / unclear** per paper, except item 9 (see table) [P2-8]. Pro applies the appraisal with a verbatim quote per rating. The human verifies it on the extraction sample (the §10 dry-run rows, and on the full run a seeded sample of extraction rows of the same design as the dry run). Discrepancies are logged.

**Branch 1 items** (low risk if met; high if violated; unclear if not stated):

| # | Item | Low risk if |
|---|---|---|
| 1 | Same split | Both classes evaluated on an identical held-out split |
| 2 | Group-level split | Split at donor / cohort / batch / environment level where the data have such structure |
| 3 | Feature selection inside folds | Selection or normalisation fitted on training folds only |
| 4 | Equal tuning | Comparable tuning effort for both classes |
| 5 | Tuned linear baseline | Linear model regularisation tuned, not default |
| 6 | Target not in input | No target-derived feature in the input |
| 7 | Metric + uncertainty | Metric stated with uncertainty (SD, CI or repeats) |
| 8 | n, p stated | Both reported |
| 9 | External test | Independent external or shifted test set present. Rated **low** if present, **absent** if not. Reported, not required; excluded from the overall RoB rule [P2-8] |
| 10 | Developer bias | Neither compared method was developed by the authors (else high) |

**Branch 2 items:**
- random or baseline selection control present;
- all rounds reported;
- initial design stated;
- real vs simulated data (simulated = high for Branch 2 claims).

**Overall RoB per row, Branch 1** (proposed rule, user to confirm at freeze):
- **High** if item 1, 3 or 6 is high.
- **Low** if items 1–6 are all low.
- **Unclear** otherwise.
- Item 9 does not enter this rule [P2-8].

**Overall RoB per row, Branch 2** [P2-8] (proposed rule, user to confirm at freeze):
- **High** if the data are simulated or there is no random or baseline-selection control.
- **Low** if all four Branch 2 items are low.
- **Unclear** otherwise.

Synthesis is **stratified by overall RoB** (§9) [R9]. The Christodoulou 2019 pattern, in which apparent ML advantages concentrated in high-RoB comparisons, motivates this stratification.

## 8. Stopping rule [R6]

### 8.1 Pre-specified batches
Batch content is fixed at freeze. No ad-hoc "refinement" batches count toward stopping.

| Batch | Content |
|---|---|
| B1 | All §4.2 queries in all §3.1 databases |
| B2 | Backward + forward snowball (OpenAlex) of all Core includes after B1, with no date limit [U-c] |
| B3 | Vocabulary expansion, pre-specified rule [P2-3]. Add to the matching block's OR-list any author keyword or MeSH term that (a) appears in ≥2 B1 Core includes and (b) is absent from that block. Additions are logged in `queries/*.tsv` and run as extensions of the fixed block structure (§4.1). |
| B4 | Snowball of all Core added in B2 or B3, with no date limit [U-c], run **only if B2 or B3 added ≥1 new Core** [P2-3] |

### 8.2 Stop condition, per branch
A branch stops only when **all** of these hold:
1. All applicable pre-specified batches have run.
2. The last batch run added **0 new Core**.
3. The last batch did not add **≥2 new Supporting AND ≥5% new Supporting** relative to that branch's cumulative Supporting [P2-4]. Condition 3 fails only if both limbs hold.
4. Known-item capture remains ≥90% (§4.3).

If condition 2 or 3 fails after B4, the branch's design goes back to the user. No further batch is added unilaterally. Any user-approved additional batch is a logged deviation.

### 8.3 Reporting
- `saturation.tsv` reports per batch: records retrieved, new after dedup, and new Core, Supporting and Context, per branch.
- Branches stop independently.
- Saturation (§8.2) is the sole stopping rule. Cost does not override it [P2-1, D8].

## 9. Synthesis plan

### 9.1 Framework and grouping
- SWiM (Campbell 2020; citation to be verified), plus a PRISMA 2020 flow per branch with the previous-pool source shown separately [R12].
- **Grouping:**
  - Branch 1: family (a1–e) × design group × split unit, stratified by overall RoB [R9].
  - Branch 2: domain × loop design, stratified by overall RoB (§7A) [P2-8].
  - Classification outcomes form a separate panel [D5].
- **No pooling** across metrics or units.
- Effect-vs-n and per-round plots are descriptive, with one panel per metric unit.

### 9.2 Direction coding, one code per row, pre-specified [R10]
1. **Non-linear better:** the reported intervals of the two classes do not overlap, favouring non-linear.
2. **Linear better:** the reported intervals of the two classes do not overlap, favouring linear.
3. **Within reported uncertainty:** the reported intervals overlap.
4. **Uncertainty not reported:** the numerical direction is recorded as a sub-label, not interpreted. Rows that report p-values alone also take code 4.

**"Reported interval"** [P2-8] means the CI, or mean ± SD, or min–max over repeats. The authors' uncertainty type is taken as reported.

Direction is coded only within a paper, on the same split, using the §7.2 selection rules.

### 9.3 Counting rules [R10]
- Direction-of-effect counts are **permitted only within a pre-defined group** (§9.1). They are always shown broken down by the four direction codes.
- **Counting by statistical significance is forbidden.**
- Counts across groups, and unqualified "k of n favour…" statements, are forbidden.

### 9.4 Ranking of candidate hypotheses (pre-specified criteria, applied in order) [R10]
**Source of candidates** [P2-7]:
- **A priori candidates.** Generated mechanically from the a priori moderator list (§9A). Each candidate is one moderator × one direction, for example "non-linear better when n/p > threshold reported by authors".
- **Post hoc candidates.** Any candidate arising from the open "other moderator reported" field (§7) is added and labelled post hoc.
- **H1–H5 and the working hypothesis are not candidates.** They are compared with the locked, dated ranked list only afterwards, in a separate step recorded in the deviation log (§14).

Ranking criteria:
1. Number of low-RoB Core rows consistent with the candidate.
2. Number of rows contradicting the candidate (fewer ranks higher).
3. Number of distinct §2.1 families with consistent rows.
4. Number of consistent rows with an external or shifted test.

Each candidate is listed with all its supporting **and contradicting** rows.

### 9.5 Certainty per group (SWiM item 7) [R10]
Proposed levels, to be confirmed at freeze:
- **High:** consistent direction across low-RoB Core rows from ≥2 independent papers, including an external-test row.
- **Moderate:** consistent across low-RoB Core rows from ≥2 independent papers, with no external test.
- **Low:** a single low-RoB paper, or rows that are mostly unclear or high RoB.
- **Very low:** only high-RoB rows, inconsistent directions, or preprint-only Core evidence [D10].

### 9.6 Reporting bias (SWiM item 6) [R10]
The synthesis discusses:
- the share of self-benchmarks (developer bias);
- untuned or absent linear baselines;
- unreported rounds in Branch 2;
- preprint-vs-journal result discrepancies;
- possible non-publication of negative non-linear results.

### 9.7 Fit to candidate hypotheses
The synthesis must report how many rows fit **no** candidate hypothesis, with candidates as defined in §9.4 [R11, P2-7].

### 9.8 After synthesis
The hypothesis is fixed only after the user approves. E design starts only after that.

## 9A. Synthesis insulation and registration (NEW) [R11]
- **Inputs to synthesis.** The synthesis prompt and the PI-review step receive **only** the extraction and RoB tables (`extract/*.tsv`, `rob/*.tsv`). They never receive CLOSING_THE_GAP, H1–H5, the working hypothesis or the core-paper readings. Prompt contents are hashed and logged as evidence of this.
- **Moderators.** The moderator list (n, p, n/p, noise, shift, split unit, leakage, tuning parity, target-in-input) is recorded here as **a priori**. Moderators found through the open "other moderator reported" field (§7) are reported as post hoc.
- **OSF pre-registration: PREPARED-NOT-SUBMITTED.**
  - A registration package (frozen protocol, known-item list, query files, prompt hashes) is prepared in `handoff/bridge/osf/`.
  - It is submitted for a timestamp only after freeze and user approval, and before the full run.
  - Until submitted, no claim of pre-registration is made.

## 10. Dry run

### 10.1 Scope [R7]
- **Queries:** Q1.1, Q1.3 and Q1.4 for Branch 1; Q2.3 and Q2.4 for Branch 2.
- **Sample:** after dedup, a **seeded random sample** of 50 records per branch (100 total). The seed is logged. Sorting by PMID is dropped.
- **Who screens:**
  - Flash screens all 100.
  - Pro screens all 100, blind to flash.
  - **The human screens all 100 title/abstracts blind to LLM output, as reference** [D7].
- **Full-text extraction:** pro (§7.1) runs it on ≤5 shortlisted papers per branch, with RoB (§7A).

### 10.2 PASS only if all of these hold
1. ≥95% of outputs are valid JSON.
2. **Screening agreement** [R7], **judged on the human reference only** [D7, P2-5]:
   - flash sensitivity on human-(core | supporting) ≥90%; AND
   - kappa (include vs not) ≥0.6; AND
   - no human-core record is in flash-(exclude | context).

   Flash-vs-pro agreement is reported as consistency only. It is not a pass criterion [P2-5].
3. ≥1 record per branch reaches Supporting or Core at title/abstract.
4. **Mandatory fields** [P2-5]:
   - The mandatory fields (class, n, split unit, metric, rounds) are filled or quoted as "not stated" in ≥80% of full texts.
   - A minimum of 2 full texts per branch is required. If fewer are shortlisted, pro-supporting records are added until 2 are reached. This top-up is logged.
5. **Cost per record measured and projection logged.** This is a reporting step, not a pass criterion [P2-1, D8].
6. **The human checks the ≤10 extraction rows and finds no class-label error** [R7].

### 10.3 FAIL
- Only queries and prompts may be revised. Inclusion criteria, families and tiers may not change.
- Log the change. Records seen under a revised prompt are excluded from any later agreement sample [R4].
- Repeat the dry run once on a fresh seeded sample. If it fails a second time, the branch's design goes back to the user.

No full run starts before the user has seen the dry-run decision.

## 11. Budget and time
**No budget ceiling** (user tops up; quality over cost) [P2-1, D8].

- **Spend reporting.** Spend is reported per stage and per branch/source in `logs/bridge_cost.json`. The stages are retrieval, pass 1, pass 2, stratum re-screen, full text, extraction, RoB and synthesis.
- **Projection method.** The dry-run projection is reported for information only. It is computed as dry-run cost per record × projected records after deduplication, for each source, including the previous pool [R12]. Two line items are added:
  - the **stratum re-screen contingency** (§6.2): pro cost per record × the size of the largest flash-exclude and flash-context strata [R5];
  - pro extraction and RoB per shortlisted paper [R8, R9].
- **Prices.** Read from the provider pages on the run date and logged in `logs/bridge_cost.json`.
- **Model use:**
  - flash: pass 1 only [R8];
  - pro: pass 2, stratum re-screens, full-text judgement, extraction, RoB [R8, R9];
  - human: agreement samples, dry-run reference, extraction and RoB verification [R4, D7];
  - Secondary reference LLM API: methods-referee review, adjudication of disagreements, PI review of the synthesis. PI review uses only the tables (§9A) [R11].
  - Separate drafting step: prose.

## 12. Outputs (`handoff/bridge/`)

| Path | Contents |
|---|---|
| `BRIDGE_PROTOCOL.md` | Frozen protocol |
| `queries/branch1.tsv`, `queries/branch2.tsv` | Full string per database, date, hits [R2, R3] |
| `queries/known_items.tsv`, `queries/known_item_test.tsv` | Known-item list and capture results [R2] |
| `search/raw_*.jsonl`, `search/dedup.jsonl`, `search/study_map.tsv` | Records, dedup, preprint↔journal mapping [R3] |
| `search/previous_pool.jsonl` | Re-screened 4,773-record source [R12] |
| `screen/pass1.jsonl`, `screen/pass2.jsonl`, `screen/stratum_rescreen.jsonl` | Screening outputs [R5] |
| `screen/agreement_sample.tsv` | Human-referenced samples [R4] |
| `fulltext/shortlist.tsv` | Full-text shortlist |
| `extract/extraction_branch1.tsv`, `extract/extraction_branch2.tsv` | Extraction tables |
| `rob/rob_branch1.tsv`, `rob/rob_branch2.tsv` | Risk-of-bias tables [R9] |
| `saturation.tsv` | Per-batch counts, B1–B4 [R6] |
| `DRYRUN_DECISION.md` | Dry-run outcome |
| `flow_branch{1,2}.md` | PRISMA flows with the previous-pool source [R12] |
| `synthesis/SWIM_tables.md` | Synthesis tables, direction codes, certainty [R10] |
| `osf/` | Registration package, PREPARED-NOT-SUBMITTED [R11] |
| `logs/bridge_cost.json`, `logs/prompts.tsv` | Cost log; prompt versions and hashes |

## 13. Risks

| Risk | Mitigation |
|---|---|
| Branch 1 sprawl | Closed family list (§2.1) [R1]; tiers; pre-specified batches (§8) [R6] |
| Vocabulary mismatch across fields | Known-item test [R2]; arXiv and OpenAlex [R3]; B3 vocabulary expansion [R6]; snowballing with no date limit [U-c] |
| Scope words admitting favourable papers after retrieval | Closed family list and definition of "neighbouring task" [R1] |
| Linear/non-linear mislabelling | Pro extraction with quotes; kernel-type field; human check [R8, D6] |
| LLM false negatives and fabricated quotes | Human reference standard [R4]; stratum re-screen [R5]; substring checks |
| Losses in the flash-context stratum | Stratified sample over all verdicts; re-screen trigger [R4, R5] |
| Branch 2 sparse in comparisons | Report sparsity as a finding |
| Confirmation bias toward the preliminary hypothesis | Criteria fixed now; synthesis insulation; mandatory contradicting rows; count of non-fitting rows; OSF timestamp [R11] |
| Low-quality comparisons driving conclusions | RoB appraisal and RoB-stratified synthesis [R9] |
| Weaker pipeline on old records | Identical pipeline for the previous pool [R12] |
| Human screener (reference standard) is the hypothesis author, and is blind to LLM output but **not blind to the review question** or the preliminary leads | Stated as a limitation in the report [U-b]. Partly mitigated by blinding to LLM output and by stratum-label removal (§6.4) [P2-6] |
| The secondary LLM adjudicator of disagreements is the **same model family as the methods referee**, so adjudication and referee review are not independent | Stated as a limitation in the report [U-b]. Adjudications are logged |
| Preprints, paywalls, cost growth | Labelling [D10]; logging; per-stage spend reporting with no ceiling (user tops up) [P2-1, D8] |

## 14. Deviation log

| Date | Change | Reason |
|---|---|---|
| 2026-11-09 | DEV-1: previous-pool agreement sample judged by a secondary reference LLM (title+abstract, blind) instead of a human; 40 random flash-excludes + 10 flash-includes | User instruction: no human reading; smarter model as proxy. Applies to the previous pool only |
| 2026-11-09 | DEV-2: previous pool holds 4,791 unique records, not 4,773 | Count from search/screened.jsonl joined to candidates.jsonl by citekey; PRISMA uses 4,791 |
| 2026-11-09 | DEV-3: queries Q1.1-Q1.9, Q2.1-Q2.7 replaced by iteration-5 strings; Q1.11 added | Known-item capture test, pre-freeze (§4.3), not a post-freeze change |

Pre-freeze revision history:
- DRAFT 2026-11-09 → REVISED DRAFT 1 (referee critique R1–R12, D1–D11 verdicts).
- REVISED DRAFT 1 → REVISED DRAFT 2 (this document: referee pass-2 fixes P2-1–P2-8; D8 resolved; U-b, U-c adopted).

## DECISIONS FOR THE USER (status after verdicts)
1. **D1** Target e: **Core-eligible under the a-rule**, via Q1.9 only [applied, R1].
2. **D2** 2015 to run date; a3 from 2010; rationale recorded [accepted].
3. **D3** Sequence-design loops: Context, or Supporting if the readout is expression or titre [accepted].
4. **D4** Simulated or retrospective loops: Context, flagged for E [accepted].
5. **D5** Classification in b only, flagged, separate panel [accepted].
6. **D6** GBLUP and the Bayesian alphabet linear; RKHS non-linear; linear-kernel RKHS linear; kernel-type field added [accepted].
7. **D7** The human screens all 100 dry-run records blind, as reference; full-run agreement samples are also human-referenced [changed, applied].
8. **D8** **Resolved by the user:** no budget ceiling; the user tops up; quality over cost. Spend is reported per stage (§11). Cost does not override saturation [resolved, applied, P2-1].
9. **D9** Previous pool: identical pipeline, separate PRISMA source [changed, applied, R12].
10. **D10** Preprints included and labelled; "sole core evidence" defined [accepted].
11. **D11** A second short referee pass before freeze [completed: `referee_pass2.md`, verdict "freeze after minor fixes"; fixes applied as P2-1–P2-8].
12. **NEW, open:** confirm the previous-pool agreement-sample size (proposed 50, ≥25 flash-excludes), the overall-RoB rules for Branch 1 and Branch 2 (§7A) and the certainty levels (§9.5).

## Optional improvements (not yet adopted; user to decide)
- Log model identifiers and versions, temperature 0, and a hash of each prompt version. State that both LLMs receiving the same prompt is a dependence. (Prompt hashing is already required by §9A.)
- Use an independent adjudicator from a different model family for disagreements. (The dependence is now stated as a limitation, §13 [U-b].)
- Define Branch 2 loop-design categories now: BO; active learning; DBTL with ML surrogate; DoE + model update; SDL.
- Add a 20% contingency on top of the projection for stratum re-screens.
- Report full strings per database per PRISMA-S. (Already largely required by §4.1.)

## Change application table

| Change | Section(s) applied | How |
|---|---|---|
| R1 | §2, §2.1, §5, §7 | Closed list of families a1–e, explicit out-of-scope list, "neighbouring task" defined, Supporting line fixed, e Core-eligible |
| R2 | §4.1–4.3, header | Known-item capture test (≥90%) before freeze; corrected Q1.1/Q1.3/Q1.7/Q2.2/Q2.4; phrase-wildcard test; MeSH added; UNVERIFIED kept |
| R3 | §3.1, §3.3, Q1.10/Q2.9 | arXiv for all Branch 1 targets; OpenAlex as general index; study-level dedup; limitations justification |
| R4 | §6.4, §10 | Human blind reference on full-run samples; separate flash/pro-vs-human kappa; a priori thresholds; fresh redraw; no dry-run overlap; pro blind |
| R5 | §6.2, §11 | Stratum re-screen trigger and action; contingency line in budget |
| R6 | §8, §12 | Fixed batches B1–B4; stop on 0 new Core, <5% Supporting, capture ≥90%; per-batch counts |
| R7 | §10 | Seeded random sample incl. Q1.1; PASS 2 sensitivity/kappa/no-core-loss; PASS 6 human class check |
| R8 | §7.1–7.2, §11 | Extraction by pro; metric, model and split selection rules; verbatim class quotes |
| R9 | §7A, §9.1 | New RoB section, Branch 1 and 2 items, low/high/unclear, human-verified, RoB-stratified synthesis |
| R10 | §9.2–9.6 | Direction codes; counting only within groups and never by significance; ranking criteria; certainty levels; reporting bias |
| R11 | §9A, §9.7, §7 | Table-only synthesis inputs; a priori moderators plus open field; non-fitting row count; OSF PREPARED-NOT-SUBMITTED |
| R12 | §3.3, §3.4, §5, §6 | No-abstract records to title screen; previous pool through the identical pipeline as a separate source; English-only limitation with count |
| P2-1 | §8.3, §10.2 item 5, §11, §13, D8 | Ceiling, Approval and the saturation override deleted; no ceiling; per-stage and per-branch/source spend in `bridge_cost.json`; projection for information only; PASS 5 made a reporting step |
| P2-2 | §5 | Supporting (iii) "neighbouring task" deleted; renumbered to exactly one of (i)–(iii) |
| P2-3 | §4.1, §8.1 | Block structure fixed, OR-lists extendable only by B3; B3 rule (term in ≥2 B1 Core includes, absent from block, logged); B4 snowballs Core from B2 or B3, run if either added ≥1 Core |
| P2-4 | §8.2 | Condition 3 fails only if ≥2 new Supporting AND ≥5% of cumulative Supporting |
| P2-5 | §10.2 items 2, 4 | PASS 2 judged on human reference only, flash-vs-pro reported; PASS 4 ≥80% of full texts, minimum 2 per branch with logged pro-supporting top-up |
| P2-6 | §6.4, §13 | Agreement-sample records shuffled across strata with logged seed, no stratum labels, stratum re-attached after human verdicts |
| P2-7 | §9.4, §9.7 | Candidates generated mechanically from a priori moderators × direction, plus labelled post hoc ones; H1–H5 compared with locked ranked list only afterwards, logged in §14 |
| P2-8 | §9.2, §7A, §9.1 | Codes 1/2 on non-overlapping reported intervals, else 3, p-values alone → 4; Branch 2 overall-RoB rule; Branch 2 grouping RoB-stratified; item 9 rated low/absent and excluded from overall rule |

User items applied in this draft:
- **D8 resolution:** §11, §8.3, §10.2, §13 and D8 (together with P2-1).
- **[U-b]:** §13 risk rows on screener non-blindness to the question and on the adjudicator–referee dependence.
- **[U-c]:** §3.1, §3.2, §8.1 and §13 for snowballing with no date limit.

## Not applied, or applied only partly, and why
- **Remaining optional improvements:** listed for user decision, not adopted. Three were adopted by the user and removed from the list: the screener limitation, the adjudicator-dependence statement and undated snowballing.
- **Known-item list (≥5 additional per branch):** the named items are not chosen here. They must come from the reading set and a hand search, which this revision cannot invent. The list is required in `known_items.tsv` before the test.
- **Known-item test:** not yet run. It is required before freeze.
- **Previous-pool sample size, overall-RoB rules (Branch 1 and the new Branch 2 rule) and certainty-level thresholds:** proposed values only. They need user confirmation at freeze.
- **§2.1 "neighbouring task" definition and its §13 mitigation reference:** left unchanged, because the pass-2 fixes did not address them. Since Supporting (iii) is deleted [P2-2], the definition no longer drives any tier rule. The user should decide before freeze whether to delete it or keep it as a scope note.
- **OSF submission:** prepared, not submitted. It requires freeze and user approval.
- **Second referee pass [D11]:** completed. No further referee pass is scheduled unless the user requests one.
- **Budget figures:** none given and none needed. There is no ceiling (D8 resolved); spend is reported per stage.
| 2026-11-10 | DEV-4: dry-run reference screener = secondary reference LLM (initial reference model call was refused by the API safety classifier; fallback reference model served), not a human | User chose an LLM reference; fallback per standing rule |
| 2026-11-10 | DEV-5: dry run 1 had no positives in a simple random sample (PASS 3 failed). Dry run 2 uses a stratified redraw: per branch 25 records found by the focused queries (B1 Q1.3/Q1.4; B2 Q2.3) + 25 found only by broad queries; seed 20261112; excludes dry-run-1 records. Same prompt (sha256 5ef5b5fb25ded339), same models, LLM reference (secondary reference model) | User approved ("go A"); sample is enriched, so sensitivity is not a population estimate |
| 2026-11-10 | DEV-6: dry run 2 failed PASS 2 sensitivity (80%, n=10). Per §10.3, prompt-only revision (prompt v2: Branch 2 abstracts with real wet-lab testing of model output but unstated refit go to "supporting" with tag refit_unclear, full text decides) and ONE repeat on a fresh stratified sample (seed 20261114, excludes dry-run-1 and -2 records). Scope file and reference prompt unchanged (reference does not see the pass-1 prompt). A second failure returns to the user | User chose option (a) |
| 2026-11-10 | DEV-7: two dry runs failed flash sensitivity (80%, 86%; pro 80%, 100%; kappa >= 0.73, no core lost). Pass 1 of the full run uses DeepSeek pro ONLY (prompt v2, sha256 a266637b5a0c86d6); flash is dropped from the pipeline. §6.2 stratum re-screen trigger is retained (pro re-screens any stratum where the reference sample finds a core record lost). Pro pass-1 sensitivity on pooled dry runs 2+3 = 15/17 (88%), not independently confirmed >= 90%; stated as a limitation | User chose option A ("go A") |
| 2026-11-10 | DEV-8 (supersedes DEV-7): user decision: pass 1 of the full run stays on DeepSeek flash (prompt v2, sha256 a266637b5a0c86d6), pro stays pass 2 as frozen. Reason given: flash reads at least 2x more records and that outweighs the sensitivity gap. Known: flash sensitivity 80% (dry run 2) and 86% (dry run 3), pooled 14/17 = 82%, below the 90% criterion; pro 15/17 = 88%. Kappa >= 0.73, no core lost in either run. Accepted risk; mitigations kept: §6.2 stratum re-screen trigger (pro re-screens a flash-exclude/context stratum if the reference sample finds a core record there), and the limitation is stated in the review | User decision, overrides the §10.2 PASS 2 sensitivity criterion |
| 2026-11-09 | DEV-9: reference screener for the full-run agreement sample is a secondary reference LLM on a blind stratified sample (single LLM; agreement = consistency, not validation), not a human as in §6.4. Same as dry runs (DEV-1, DEV-4). User decision. |
| 2026-11-09 | DEV-10: OSF registration NOT submitted (user decision: not needed for an MSc review). §9A registration item void. Draft package kept in handoff/bridge/osf/ (unused). Freeze is therefore datable only by git history. |
