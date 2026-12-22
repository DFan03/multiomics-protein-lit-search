# Two-arm protocol (frozen on 2026-11-09)

Status: pre-specified before any Arm L/N screening or reading. Changes are logged under "Deviations" with date and reason.

## 1. Purpose
User decision 2026-11-09: keep the direct evidence (papers that compare linear and non-linear models in one paper). Add an indirect tier built from single-arm papers. Arm L = linear model, Arm N = non-linear model. Both predict protein from at least two measured omics layers.

## 2. Tiers
| Tier | What it contains | May conclude |
|---|---|---|
| D direct | 6 multi-omics strata + 9 single-omics strata (strict-linear recount) | Per-paper verdict (win / mixed / tie), reported per stratum |
| I indirect-anchored | Arm L and Arm N papers that share an anchor, split level and protein-wise metric | Descriptive anchored contrast per pair, with the transitivity assumption stated per pair |
| C context | Single-arm papers with no anchor | Description only. NO verdict column |

Rules for all tiers:
- No vote counting across arms.
- No pooling across metrics or metric units.
- Only anchored pairs are compared (Bucher 1997 logic).
- Each anchored pair states its transitivity assumption in one sentence (same task, population, preprocessing, comparable tuning).
- Tier D and tier I are never merged into one count.

## 3. Operational definitions
| Class | Definition | Examples |
|---|---|---|
| Linear | Prediction is affine in the measured features or in a linear latent. Fitted by (penalised) least squares, PLS, CCA/DIABLO, or a linear factor model with a linear decoder | OLS, ridge, lasso, elastic net, PLS, CCA, DIABLO, MOFA+ |
| Non-linear | Any estimator outside that class | NN/MLP, trees/forests/boosting, kernel SVR, VAE with non-linear decoder, GNN |
| Non-parametric transfer pipeline | Neighbour/anchor mapping, not a fitted parametric model | Seurat anchors/WNN, LIGER, scArches mapping. Never labelled linear |

- Classify by estimator family, not by software name (a "Seurat" paper may use a ridge step; check the method).
- Two independent readers label this field. Disagreements are listed, then resolved by a third look. Report Cohen's kappa.

## 4. Eligibility for an arm
All must hold:
1. At least 2 measured input layers. RNA alone does not count.
2. Protein-level target (MS proteomics, CITE-seq ADT, titer/expression).
3. Held-out evaluation.
4. Target protein is NOT in the input at test time. If it is, the task is denoising/imputation: context tier only.

The only allowed sensitivity analysis: input-layer tag "yes" versus "yes or unclear" (57 vs 76 candidates in search/screened.jsonl). Report both counts and both results. The counts are reproduced by `scripts/count_arm_candidates.py` (exact tags: c2 = yes, c3 != yes, c1 = yes [57] or yes/unclear [76]; ids in `search/arm_candidates.tsv`). A different filter gives different counts, so this filter is the frozen one (saved 2026-11-09).

## 5. Anchors (fixed before looking at which papers use them)
1. NCI-CPTAC DREAM 2017 proteogenomic challenge
2. NeurIPS 2021 Open Problems multimodal, GEX to ADT
3. Seurat v4 PBMC CITE-seq (Hao 2021)
4. CBMC / BMNC
5. PBMC 10k / 5k

Anchored pair = same anchor + same split level (cell, donor, batch, cohort) + same metric unit (cell-wise or protein-wise). No anchor can be added after screening starts.

## 6. Extraction schema (one row per paper)
| Field | Note |
|---|---|
| target type (stratum) | |
| input layers | list |
| target-in-input at test | y/n + quote |
| dataset ID / accession | |
| split unit and held-out type | |
| metric and unit | cell-wise vs protein-wise |
| n train / test, n proteins | |
| baseline type | none / mRNA proxy / penalised linear / kNN pipeline |
| baseline tuning reported | y/n |
| self-benchmark | y/n (authors compare own method) |
| repeats / seeds | |
| code / data available | |

Quality appraisal: PROBAST-style items (Wolff 2019) and CHARMS-style extraction (Moons 2014), adapted; reporting checked against TRIPOD+AI (Collins 2024).

## 7. Frozen rules
- No EXPECTED_CORE number. We do not aim for a count.
- Run once over the full screened pool.
- Report whatever count results, even if Arm L = 0.
- Deviations are logged with date and reason (section 12).
- Synthesis follows SWiM (Campbell 2020): no meta-analysis, structured tables, direction of effect only inside anchored pairs.

## 8. Screening validation
- Hand-screen all 57 (and all 76) candidates at abstract + methods level.
- Separate random sample of 150 of the ~658 X2 exclusions, dual-screened.
- Report Cohen's kappa and the false-negative rate.
- Rule of three: 0 misses in 150 gives a 95% upper bound of about 2% (3/150).
- If misses are found, the exclusion stratum is re-screened in full and the event logged.

## 9. Dry run (10 papers; no full run before the decision)
Linear-tagged (5): pmid37924947, pmid42747208, pmid24045772, pmid27923063, pmid40633542.
Non-linear-tagged with c4 yes/unclear (5, chosen from search/screened.jsonl only, proposal): pmid38857453, pmid37798250, pmid36459654, pmid35969737, pmid37167320 (c1 yes or unclear; swap only if a paper is obviously not protein-target, and log the swap).

Per paper record: layers >= 2 (y/n), held-out and split unit, target-in-input, anchor present, metric unit, baseline type, minutes spent.

DECISION RULE (written now): go to full Arm L/N extraction only if
- at least 3 of 5 linear-tagged papers survive C1 + C4, AND
- at least 1 anchor is shared with a direct-tier paper or an Arm N paper.

Otherwise record "Arm L has no anchored evidence" as a finding and keep the 6 + 9 direct design.

## 10. Citations (to verify in PubMed; citation-checker has not run)
- Bucher 1997, adjusted indirect comparison.
- Song 2003, BMJ, indirect comparisons.
- Campbell 2020, BMJ, SWiM reporting guideline.
- Page 2021, PRISMA 2020.
- Wolff 2019, PROBAST.
- Collins 2024, TRIPOD+AI.
- Moons 2014, CHARMS.
- Christodoulou 2019, comparison of ML and logistic regression for clinical prediction.
No journal, volume or DOI is given here on purpose; add them only after verification.

## 11. Open items for the user
1. Who does the hand-screening (user, a second human, or API reader labelled as such)? Authorship and AI-use wording depend on it.
2. Does the research-question wording change? Now "predicted from other omics layers"; the indirect tier may need "within and across studies".
3. Cost: a full read of 57-76 papers with DeepSeek flash is a batch job. Ask first, with a dry-run time estimate and live log.

## 12. Deviations log
| Date | Change | Reason |
|---|---|---|
| (none) | | |
| 2026-11-09 | Section 2 count "6 multi-omics + 9 single-omics" was defined by the reader's tier (>=2 layers in the model, including training-time layers; handoff/select/SELECTION.tsv tier 1 vs 2). Recount v2 (handoff/recount/recount_v2.tsv) re-assigns strata by layers available AT TEST and target-in-input (section 4.1, 4.4). Result: multi-omics at test = 2 (DREAM pmid32710834: copy number + transcript; scVAEIT pmid36459654: DOGMA-seq task RNA+ATAC -> protein, partial); single-omics at test = 11; gayoso2021totalvi moved to context tier (target protein is input); pmid34179082 is a review (ineligible). DGAT, CMOT, scMM moved from multi to single (inference from RNA only; second layer used in training only). Frozen section 2 text is NOT edited; "6 + 9" stays as the pre-registered count. Labels also split: "not assessable" -> no_linear_comparator (5) / pending_verification (2: hu2024, fu2025) / ineligible_review (1). | Methods audit (changes/review/handoff/recount_audit.md) flagged the unexplained drop 6 -> 1-2 and the merged "not assessable" bin. Provisional: second reader is one LLM (DeepSeek pro), kappa 0.715 on verdict; no human second reader yet. |
| 2026-11-09 (correction, user) | Corrects the row above: moving DGAT, CMOT and scMM to 'single-omics' wrongly discarded the fusion-at-training information. Training-time fusion IS relevant. Strata are now two-axis (layers at TRAIN x layers at TEST): MM (multi train, multi test) = DREAM, scVAEIT (partial); MS (multi train, single test) = DGAT, CMOT, scMM; SS = 8 papers (train side taken from the reader tier, not individually re-verified); context = totalVI; n/a = 1 review. Column `design_group` in recount_v2.tsv. Per-group reporting only, no pooling. | User point on the quick-take: a model trained on fused multi-omics but used on one layer is a useful paper but a different group from multi-train/multi-test. |
