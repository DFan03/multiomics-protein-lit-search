# Master table: matched linear vs non-linear contrasts (v6)

Built from the 129 inventory records (`handoff/inventory/out/*.json`), with Addenda B and C of `handoff/evidence/EVIDENCE_NOTES_v2.md` already in the records. Counts come from `scripts/recount_v5.py`, which writes `handoff/v6/recount.json`. The figure is `docs/fig_matched.png`, made by `scripts/fig_matched.py`. All values are taken from the records or the paper text. Where a value is missing, the cell says "not reported".

## Rule

A record counts as a **matched contrast** only when the study itself evaluated a linear parametric arm and a non-linear parametric arm on the same inputs and the same held-out samples.

Model classes:

- **mRNA-proxy**: the cognate transcript is used directly as the prediction.
- **linear parametric**: OLS, ridge, LASSO, elastic net, PLS, GLM.
- **non-linear parametric**: trees, boosting, SVM or KRR with a non-linear kernel, MARS, neural networks.
- **neighbour-based**: Seurat anchors, kNN, WNN.

Comparisons that do not count as matched:

- proxy vs non-linear
- neighbour-based vs anything
- a linear arm whose numbers were copied from another paper or not refit on the same split

## Count summary

| Count | Records | Draft v5 |
|---|---|---|
| Shortlisted / read / unread | 155 / 129 / 26 | 155 / 129 / 26 |
| Relevant (yes / partly) | 86 (32 / 54) | 86 (32 / 54) |
| Relevant: bulk / single-cell / both | 50 / 34 / 2 | 50 / 34 / 2 |
| Tiers A / B / C | 2 / 2 / 82 (A: 32710834, 38438709; B: 40038818, 42021407) | 2 / 2 / 82 |
| Direction among relevant | no_comparison 65, nonlinear_better 6, within_uncertainty 7, linear_better 4, not_reported 4 | not stated in this form |
| **Matched contrasts X** | **16 of 86**: 10 bulk, 5 single-cell, 1 both (Tsai 2026). That is 11 bulk and 6 single-cell contrasts if the "both" paper is counted in each. | not stated |
| Matched contrasts with a numeric same-metric delta | 8 | not stated |

**Contradictions found:**

1. `EVIDENCE_NOTES_v2` Addendum A and earlier project state notes give 85 relevant (32 yes, 53 partly) and no_comparison 64. The records give 86 (32 yes, 54 partly) and no_comparison 65. The draft's 86 agrees with the records. The draft says (Ellegate et al. 2022) was later counted as relevant, which accounts for the extra record. The notes and STATE are stale.
2. Hanhart 2024 (38438709) is not double-counted. Its record says single_cell, and the 2 "both" records are 41816284 (Tsai 2026) and one other paper. This agrees with draft section 5.3.
3. Tier B is weaker than it looks. Of the two tier-B records, Li 2025 (40038818) contains no linear arm (Seurat plus neural networks only). Only Fisher 2026 (42021407) gives a tier-B linear vs non-linear contrast, and it has no numbers.
4. Citation form: Zur 2013 (24564391) and Gunawardana 2013 have two authors each, so they should be cited as "Zur and Tuller 2013" and "Gunawardana and Niranjan 2013". The draft writes "Zur et al. 2013". Author counts were checked in PubMed.

## Table

Delta is the best non-linear arm minus the best linear arm, in the paper's own metric. A positive delta means the non-linear arm was better; error metrics (RMSE, MAE) were sign-flipped to keep this convention. "n" names its unit.

| # | Citation | Organism / data | Independent n (unit) | Inputs | Linear arm (tuning) | Non-linear arm (tuning) | Split unit | Metric (axis) | Delta (uncertainty) | Direction | Record |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Tuller et al. 2007 | S. cerevisiae, bulk | genes; training n not reported (238-gene unseen set) | mRNA, tAI, evolutionary rate (+32 features) | linear regression, greedy feature selection | SVM with radial/polynomial/sigmoid kernels (tuning not reported) | genes, random 80/20, 10^5 repeats | Spearman, across genes | not reported ("no significant gain", numbers not shown) | within_uncertainty | handoff/inventory/out/18159940.json |
| 2 | Gunawardana and Niranjan 2013 | S. cerevisiae, bulk | 1,895 proteins (genes) | 37 features incl. mRNA; LASSO picks 5 | linear regression on 5 LASSO-selected features (LASSO γ over 20 values, bootstrap) | MLP with 10 hidden units (no search) | genes, 5-fold CV | correlation, across genes | not reported (numbers stripped from text) | linear_better (authors' claim, no numbers) | handoff/inventory/out/24045772.json |
| 3 | Guimaraes et al. 2014 | E. coli, bulk | 824 genes, one condition | mRNA + 107 sequence features | PLS, 16 predictors (CV R² 0.65); also MLR | NN, SVM, RF via rminer (tuning not reported) | genes, 10-fold CV | R², across genes | not reported (Supp. Fig. S3 only) | linear_better (authors' claim, supplement only) | handoff/inventory/out/24510099.json |
| 4 | Zur and Tuller 2013 | S. cerevisiae, bulk | genes; n not reported in main text | 5,323 transcript features | greedy forward linear regression (tuning not reported) | MARS (tuning not reported) | genes, 100 random splits, median | correlation, across genes | +0.01 (0.71 vs 0.70); spread not reported | within_uncertainty | handoff/inventory/out/24564391.json |
| 5 | Yang et al. 2020 (CPTAC DREAM) | human tumours, bulk | 108 breast, 82 ovarian test patients (Results) | RNA-seq + CNA (± prior knowledge) | best linear team DMIS_PTG LASSO (team-tuned); organiser elastic net (α 0.5, λ by 5-fold CV ×10) | winner: RF hybrid + mRNA proxy, weighted ensemble (team-tuned) | patients, blinded confirmatory cohort | Pearson per protein across patients, mean over proteins | breast +0.073 (0.5052 vs 0.4324); ovarian +0.025 (0.5284 vs 0.5036). Bootstrap 95% CIs in figures only: breast not overlapping, ovarian overlapping | nonlinear_better (breast); within_uncertainty (ovarian) | handoff/inventory/out/32710834.json; supp/32710834/NUMBERS.md |
| 6 | Srivastava et al. 2022 | human CPTAC, 8 cancer types, bulk | up to 958 samples | RNA-seq feature sets (self, CORUM, STRING, whole transcriptome) | MLR; elastic net (internal 5-fold CV) | RF (500 trees, depth 4, fixed); GBR (fixed) | samples, single random 80/20 | Pearson per protein across samples, median | not reported per model (median r rose 0.398 → 0.599 for both EN and RF) | within_uncertainty | handoff/inventory/out/36356032.json |
| 7 | Cranney and Meyer 2024 (preprint) | human CPTAC, 10 cancer types, bulk | 1,256 samples | 59,286 transcripts | linear regression (tuning not reported) | NAS-optimised NN (Bayesian NAS); RF (fixed) | samples, random validation split (100×2 CV for MSE) | R² per protein (Fig. 2C) | not reported (figure only) | nonlinear_better (figure only) | handoff/inventory/out/39026798.json |
| 8 | Yeh et al. 2024 | human cell lines (DepMap), bulk | cell lines; n with protein data not reported | RNA-seq, top 5,000 genes | elastic net, LASSO (tuning in Supp. S1 only) | TransCell (KerasTuner), DNN, RF | cell lines, random 5-fold CV | Spearman per protein across cell lines | not reported (EN 0.794, 95% CI 0.745–0.843; TransCell value not given, P = 0.153) | within_uncertainty | handoff/inventory/out/39240541.json |
| 9 | Islam et al. 2025 | P. denitrificans, bulk | 4 replicates × 2 strains = 8 cultures | metabolomics (+ proteomics at OD 0.6) | ridge, LASSO (grid search); PLS | RF, XGBoost (fixed) | cultures, LOOCV | MSE (fold changes) | not reported (Supp. Fig. S2 only) | linear_better (weak, supplement only) | handoff/inventory/out/41195419.json |
| 10 | Arnaout et al. 2026 | human CPTAC, 10 cancer types, bulk | 1,351 samples | own mRNA + STRING-interactor mRNA + covariates | OLS per gene (no hyperparameters) | RF, 100 trees (defaults) | samples, 5-fold random CV | Pearson per gene across samples, median | −0.06 (0.58 vs 0.64); without own transcript −0.05 (0.49 vs 0.54); no uncertainty | linear_better | handoff/inventory/out/42747208.json |
| 11a | Tsai et al. 2026 (bulk arm) | human TCGA tumours, bulk | 6,813 tumours (ICGC external 3,053) | RNA-seq, 13,995 genes | univariate LR, multivariate LR, CCA (defaults) | DeepGxP 1D-CNN (Hyperas-tuned); XGBoost, SVM (defaults) | samples, 10-fold CV | Pearson per protein across samples | not reported (DeepGxP 0.680 ± 0.004; mLR values in Table S3 only) | nonlinear_better | handoff/inventory/out/41816284.json |
| 11b | Tsai et al. 2026 (single-cell arm) | human PBMC CITE-seq | cells; donors not reported (train on time point 0, test on time points 3 and 7) | scRNA (SCTransform + MAGIC) | linear regression (regularisation not stated, defaults) | DeepGxP (tuned); XGBoost, sciPENN (defaults) | time point (cells from later visits) | Pearson per protein across cells, median | +0.356 (0.576 vs 0.220); no uncertainty | nonlinear_better | handoff/inventory/out/41816284.json |
| 12 | Becht et al. 2021 | mouse lung flow cytometry, single-cell (protein from protein) | about 28.7M events from 15 mice; split pools mice | 14-colour backbone markers + FSC/SSC | LASSO (penalty by 10-fold CV) | XGBoost, SVM-RBF, NN (shared defaults) | events, 50/50 random | AUC per marker, median | +0.17 to +0.18 (0.88–0.89 vs 0.71); no uncertainty | nonlinear_better | handoff/inventory/out/34550730.json |
| 13 | Yang et al. 2023 (CrossmodalNet) | human CITE-seq: HSPC, myeloid, PBMC | cells; 4 donors (HSPC), donors not reported (myeloid), 8 (PBMC) | scRNA + time label | linear regression, ridge (sklearn defaults) | CrossmodalNet (100-trial search), LightGBM (randomised CV), MLP (Ray) | cells, random (in-distribution) | Pearson on test cells (aggregation not stated) | HSPC +0.033, myeloid +0.047, PBMC +0.061 (best non-linear vs best linear); no uncertainty | nonlinear_better | handoff/inventory/out/37798250.json |
| 14 | Hanhart et al. 2024 (scLinear) | human BMMC CITE-seq (NeurIPS 2021) | cells; 66,175 in dataset, train/test sizes not reported | 300 SVD components of GEX, z-scored (SVD transductive) | scLinear, OLS (no tuning) | KRR_new: 10-model ensemble of RBF KRR (γ = 0.005, α = 0.2, fixed) | official competition test set | RMSE, over cells × proteins | +0.025 (RMSE 0.3579 vs 0.3831, sign flipped); mean of 3 seeds, no uncertainty | nonlinear_better | handoff/inventory/out/38438709.json; supp/38438709/NUMBERS.md |
| 15 | Kirchgaessner et al. 2025 | human breast cancer t-CyCIF imaging, single-cell (protein from protein) | 4 patients (8 biopsies); 475,359 cells | 15 other proteins (± spatial neighbours) | elastic net (ElasticNetCV) | LightGBM (Ludwig config, tuning not described) | leave-one-patient-out, 30 repeats | MAE per protein, mean | +0.01 (MAE 0.10 vs 0.11, sign flipped); SDs 0.06/0.07 across proteins, not of the delta | within_uncertainty | handoff/inventory/out/40404617.json |
| 16 | Fisher et al. 2026 | human PBMC CITE-seq (Hao) | cells; 8 donors | scRNA, whole transcriptome | scLinear (defaults) | sciPENN, totalVI, BABEL, scMMT, cTPnet (defaults); Seurat is neighbour-based | cells, random 80/20 | Pearson per protein across cells | not reported (figure only, "similar") | within_uncertainty | handoff/inventory/out/42021407.json |

**Candidates excluded, with reasons** (also listed in `recount.json`):

| Record | Reason for exclusion |
|---|---|
| 24532840 | linear arm is published coefficients that were not refit |
| 20739923, 27434306 | linear arm appears only in the supplement, with no stated held-out split |
| 19447782, 21687592 | linear numbers copied from earlier work |
| 31410451, 31870366, 30346651 | proxy only |
| 39333715 | in-sample BIC |
| 40787642, 35969737 | simulation only |
| 38483032 | Seurat only |
| 34620862 | CCA + kNN only |
| 37359727 | no split |
| 42583200 | "best linear predictor" not defined |
| 40909507, 39131290, 31101858 | only one class, or no comparison |

The remaining 70 relevant records have direction no_comparison, and none of them has an unexplained direction (checked in the script).

## Findings

**Kernel ridge (Hanhart 2024, 38438709).** KRR_new uses an RBF kernel, so it counts as non-linear and the tier-A single-cell ranking stays as it is. The kernel was confirmed in the public code `github.com/DanHanh/scLinear_appendix` (`scripts/prediction.py`, `KernelRidgeEnsemble`):

- `KernelRidge(alpha=0.2, kernel='rbf', gamma=1/(2*10**2))`, i.e. γ = 0.005.
- It is an ensemble of 10 models, each fit on half of the batches, with fixed hyperparameters.
- It adapts the NeurIPS 2021 winner, Guanlab-dengkw.

scLinear is unregularised OLS (`LinearRegression()`) on the same 300-component SVD inputs.

The draft's hedge "kernel is not stated" can therefore be replaced by "RBF kernel ridge ensemble (from public code)". Four caveats apply:

1. Ensembling is confounded with non-linearity.
2. The SVD is fit on train plus test (transductive).
3. No uncertainty is given for the 0.025 RMSE gap.
4. The linear arm is untuned.

The same RBF finding applies to the Guanlab KRR comparator in 42583200, so that comparator is non-linear.

**Seurat.** Seurat anchors, kNN and WNN are placed in the neighbour-based class, separate from both linear and non-linear parametric models. As a result, 38483032 (Seurat called "linear" by its authors) and 34620862 are not matched contrasts. In Fisher 2026, the matched contrast is scLinear vs the neural-network methods, not scLinear vs Seurat. This is a change from the frozen rule in STATE ("Seurat treated as non-linear pipeline"), and the draft's background section says the same thing ("counted here as non-linear (neighbour-based)"). Under the new rule, no single-cell count of matched contrasts changes, because every Seurat-comparing paper that is matched also has a parametric non-linear arm.

**DREAM proxy (32710834): fix the number, do not drop it.** The paper text gives "R = 0.53 versus R = 0.47 ... utilizing the corresponding transcript level as a proxy". The 0.53 is the ovarian winner, so the 0.47 is ovarian. A recomputation from the challenge's per-protein file `Corr_Ovarian_proxy.csv` gives a mean of 0.4745 (n = 4,528 proteins with transcripts; median 0.511). Suggested wording: "transcript proxy r = 0.47 on ovarian tumours (paper text; recomputed 0.4745 over 4,528 proteins)". On those same 4,528 proteins the winner reached 0.55 (paper text), so the like-for-like gap over the proxy is about 0.08. The breast proxy value appears in Fig. S4 only, and is "not reported" as a number.

**Matched contrasts with numbers.** Of the 16 matched records, 8 report a numeric delta.

- Bulk:
  - DREAM: +0.073 and +0.025.
  - Zur and Tuller: +0.01.
  - Arnaout: −0.06 and −0.05.
- Single-cell:
  - Tsai: +0.356.
  - Becht: AUC +0.17 to +0.18, protein from protein.
  - Yang 2023: +0.03 to +0.06.
  - Hanhart: RMSE +0.025.
  - Kirchgaessner: MAE +0.01, protein from protein.

Only DREAM gives any interval, and it is figure-only. The metrics differ, so the deltas cannot be pooled.
