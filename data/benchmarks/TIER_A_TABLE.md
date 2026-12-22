# Tier A & Tier B Shared-Benchmark Evidence Tables

Generated: 2026-11-24 (UTC).
Pipeline: 551 unique deduplicated candidates (Europe PMC forward citations + OpenAlex forward citations of Yang 2020, Lance 2022, Luecken 2021, Luecken 2025, DANCE + keyword & arXiv searches) -> 121 non-excluded after high-recall title/abstract screening (`handoff/benchmarks/CANDIDATES.tsv`) -> **117/121 (96.7%) full texts extracted** (`handoff/benchmarks/out/BM-*.json`; 5 `pro` dry run + 112 `deepseek-flash` V4.1; **1,733/1,802 = 96.2%** DeepSeek inline verbatim text quotes matched alnum-normalised; **100% of priority papers obtained**) + **4 minor conference/thesis items unobtained** (`BM-0309`, `BM-0390`, `BM-0486`, `BM-0505`).

Counts across the 117 extracted papers: **9 Tier A**, **32 Tier B**, **23 Tier C**, **53 excluded**.

---

## Benchmark B1: NCI-CPTAC DREAM Proteogenomics Challenge (Bulk Tumours)

**Official task & test set:** Predict protein levels (Sub-challenge 2) or phosphoprotein levels (Sub-challenge 3) from RNA-seq + CNA on blinded CPTAC confirmatory cohorts (**108 breast** tumours, 8,649 proteins; **62 final-round ovarian** tumours, 5,220 proteins, after 20 leaderboard ovarian tumours). Primary metric: mean per-protein Pearson *r* across patients; secondary: NRMSE.

### B1 Tier A Leaderboard (3 papers; all from the original challenge)

| Source (CID) | Sub-challenge | Method / Team | Model Class | Cohort | Mean Pearson *r* | NRMSE | Uncertainty / Significance | Notes / Confounds |
|---|---|---|---|---|---:|---:|---|---|
| Yang et al. 2020 (`BM-0138`, PMID `32710834`) & Li & Guan 2019 (`BM-0057`, PMID `31870366`) | SC2 Protein | **Hongyang Li & Yuanfang Guan** (1st place) | `hybrid_or_ensemble` (mRNA proxy + per-gene RF + pan-cancer RF) | Breast (108) | **0.5052** (0.51) | **0.1717** | 95% bootstrap CI non-overlapping vs DMIS_PTG (Supp. Fig. S5); BF = ∞ | Confounds RF with mRNA-proxy stacking and cross-cancer pooling; cancer-specific model drops to 0.38 |
| Yang et al. 2020 (`BM-0138`) | SC2 Protein | **DMIS_PTG** (best linear team) | `linear_parametric` (5-fold CV LASSO + BioGRID/CORUM priors) | Breast (108) | **0.4324** | **0.1835** | 95% bootstrap CI below winner | Trained on breast RNA-seq |
| Yang et al. 2020 (`BM-0138`) & Li & Guan 2019 (`BM-0057`) | SC2 Protein | **Hongyang Li & Yuanfang Guan** (1st place) | `hybrid_or_ensemble` (mRNA proxy + per-gene RF + pan-cancer RF) | Ovarian (62) | **0.5284** (0.53) | **0.1863** (0.186) | **Overlapping 95% CI** vs DMIS_PTG (declared tie; paired BF = ∞) | Cancer-specific model drops to 0.44; experimental replicate ceiling *r* = 0.59, NRMSE = 0.179 (`BM-0057`) |
| Yang et al. 2020 (`BM-0138`) | SC2 Protein | **DMIS_PTG** (best linear team) | `linear_parametric` (5-fold CV LASSO + BioGRID/CORUM priors) | Ovarian (62) | **0.5036** | **0.1963** | Overlapping 95% CI with winner | Trained on ovarian microarray (test is RNA-seq) |
| Yang et al. 2020 (`BM-0138`) | SC2 Protein | **Transcript proxy** | `mRNA_proxy` | Ovarian | **0.47** (0.4745 on 4,528 matched) | — | Not reported | Direct cognate mRNA; no fitted weights |
| Yang et al. 2020 (`BM-0138`) | SC2 Protein | **Collaborative global ensemble** (top 4 teams: Guan + DMIS_PTG + HYU + DEARGENpg) | `hybrid_or_ensemble` | Breast (108) / Ovarian (62) | **0.506** (Br) / **0.56** (Ov) | **0.18** (Ov) | *P* > 0.99 (Br); *P* < 0.05 (Ov) vs best final-round | Post-challenge collaborative phase |
| Yang et al. 2020 (`BM-0138`) & Li & Guan 2020 (`BM-0129`, PMID `31410451`) | SC3 Phospho | **Hongyang Li & Yuanfang Guan** (1st place) | `hybrid_or_ensemble` (protein proxy + site/cross-tissue RF) | Breast (108) / Ovarian (62) | **0.42** (Br) / **0.33** (Ov) | — | BF = ∞ vs Ardigen LARS | Team mean across submissions: 0.17 ± 0.16 (Br), 0.11 ± 0.11 (Ov); collaborative ensemble (Guan + Ardigen LARS) reached 0.48 (Br, NRMSE 0.16) / 0.37 (Ov, NRMSE 0.20) |

**B1 takeaway:** Across all 117 extracted papers (100% of priority B1 candidates read), **no independent post-2020 publication or preprint scored a new model on the blinded DREAM confirmatory cohorts**. All 8 post-challenge CPTAC studies use custom splits (Tier B below); notably, `BM-0017` (*Briefings in Bioinformatics* 2022, 13 ML models across 20 CPTAC/TCGA datasets) independently confirms that **proxy stacking (+~15% *r*) drives the gain while classical linear vs. non-linear models perform comparably** (`baselineEN` won 6/20 datasets).

---

## Benchmark B2: NeurIPS 2021 Multimodal Single-Cell Data Integration — GEX2ADT (Single-Cell CITE-seq)

**Official task & test set:** Predict 134 surface-protein ADTs from scRNA-seq (GEX) on human BMMC CITE-seq (GSE194122; 66,175 train cells; **1,000 official competition test cells** across 3 batches). Official metric: global **RMSE** over test cells × proteins (lower is better).

### B2 Tier A Leaderboard (4 papers; 2 with direct linear vs. non-linear contrasts)

| Source (CID) | Setting | Method / Entry | Model Class | Official GEX2ADT RMSE | Uncertainty | Notes / Confounds |
|---|---|---|---|---:|---|---|
| Hanhart et al. 2024 (`BM-0180`, PMID `38438709`) | Post-comp. (transductive 300-SVD) | **KRR_new** (10-model RBF-KRR ensemble) | `nonlinear_parametric` | **0.3579** | Mean of 3 seeds (no SD/CI) | Fixed γ=0.005, α=0.2; 10-model ensemble; transductive SVD on train+test GEX |
| Wen et al. 2022 (`BM-0523`, KDD 2022) | Post-comp. (transductive graph) | **scMoGNN\* (Ensemble)** | `nonlinear_parametric` (GNN ensemble) | **0.3809** | Mean of 10 runs (no SD/CI) | Beats `scLinear` (0.3831) and 1st-place `Dengkw*` (0.3854) |
| Hanhart et al. 2024 (`BM-0180`) | Post-comp. (transductive 300-SVD) | **scLinear** (OLS on 300 SVD comps) | `linear_parametric` | **0.3831** | Mean of 3 seeds (no SD/CI) | Unregularised OLS; rank 2/45 in Hanhart re-scoring; ahead of all 41 competition entries |
| Lance et al. 2022 (`BM-0240`, PMLR 176) & Wen et al. 2022 (`BM-0523`) | Official competition (1st place) | **Guanlab – dengkw\*** (RBF-KRR ensemble) | `nonlinear_parametric` | **0.3854** | Not reported (Lance 2022 notes training stochasticity substantially affected ranks) | 1st place in NeurIPS 2021 GEX2ADT |
| Wen et al. 2022 (`BM-0523`) | Post-comp. (transductive graph) | **scMoGNN (Single)** | `nonlinear_parametric` (GNN) | **0.3885** | Mean of 10 runs (no SD/CI) | Single GNN model |
| Wen et al. 2022 (`BM-0523`) | Official competition | **scMoGNN\*** (competition GNN ensemble) | `nonlinear_parametric` | **0.3898** | Mean of 10 runs (no SD/CI) | Official competition submission |
| Wen et al. 2022 (`BM-0523`) | Official competition | **ScJoint\*** (NN ensemble, TF-IDF + HVG) | `nonlinear_parametric` | **0.3954** | Not reported | Official competition submission |
| Hanhart et al. 2024 (`BM-0180`) | Post-comp. (shared 300-SVD) | **Vanilla_NN** | `nonlinear_parametric` | **0.4058** | Mean of 3 seeds (no SD/CI) | Re-scored on shared 300-SVD inputs |
| Wen et al. 2022 (`BM-0523`) | Official competition | **LS. Lab\*** (RF + CatBoost + kNN) | `hybrid_or_ensemble` | **0.4065** | Not reported | Combines trees + neighbour-based kNN |
| Wen et al. 2022 (`BM-0523`) | Official competition | **Novel** (encoder-decoder + LSI) | `nonlinear_parametric` | **0.4153** | Not reported | Official competition submission |
| Hanhart et al. 2024 (`BM-0180`) | Post-comp. (shared 300-SVD) | **Babel_Dance** | `nonlinear_parametric` | **0.4158** | Mean of 3 seeds (no SD/CI) | Re-scored on shared 300-SVD inputs |
| Wen et al. 2023 (`BM-0366`, CIKM 2023, PMID `37645040`) | **Inductive** (strictly no test-set SVD/graph) | **scMoFormer** (heterogeneous graph transformer) | `nonlinear_parametric` | **0.41987** | **± 0.00234** (SD, 5 runs) | No linear arm evaluated; MAE 0.28289 ± 0.00223, cell-wise *r* = 0.87698 ± 0.00121 |
| Wen et al. 2023 (`BM-0366`) | **Inductive** | **ScMoGNN (inductive)** | `nonlinear_parametric` | **0.42576** | **± 0.01180** (SD, 5 runs) | **+0.037 RMSE worse** than transductive `scMoGNN` (0.3885)! |
| Wen et al. 2022 (`BM-0523`) | Official competition | **Cajal** (FFNN + prior-knowledge features) | `nonlinear_parametric` | **0.4393** | Not reported | Virtually tied with linear baseline |
| Wen et al. 2022 (`BM-0523`) | Official competition baseline | **Organiser Baseline** (tSVD + linear regression) | `linear_parametric` | **0.4395** | Not reported | Organisers' linear baseline; Lance et al. 2022 notes only some submissions beat it |
| Wen et al. 2023 (`BM-0366`) | **Inductive** | **BABEL** / **CMAE** / **scMM** | `nonlinear_parametric` | **0.45387** / **0.51549** / **0.64067** | ± 0.00738 / ± 0.00857 / ± 0.00722 (5 runs) | All inductive neural models trail transductive OLS (`scLinear` 0.3831) |

**B2 takeaway:** Expanding beyond `scLinear` (`BM-0180`) to include `Lance et al. 2022` (`BM-0240`), `scMoGNN` (`BM-0523`), and `scMoFormer` (`BM-0366`) reveals **two critical findings**:
1. Both linear models (`Organiser Baseline` 0.4395; `scLinear` 0.3831) and non-linear models (`KRR_new` 0.3579; `scMoGNN*` ensemble 0.3809; `Dengkw*` 0.3854; `scMoFormer` inductive 0.41987) span overlapping performance ranges depending heavily on **preprocessing and ensembling**.
2. **Transductive vs. inductive preprocessing dominates model class:** `ScMoGNN` drops by **0.037 RMSE** (`0.3885` → `0.42576`) when forced to run inductively without test-set graph/SVD access—larger than the entire `0.025` RMSE gap between `KRR_new` (`0.3579`) and `scLinear` (`0.3831`)!

---

## Benchmark B3: Kaggle 2022 / NeurIPS 2022 Open Problems — Multimodal Single-Cell Integration (CITE-seq, CD34+ HSPC)

**Official task & test set:** Predict 140 surface-protein ADTs from scRNA-seq across held-out future timepoints (day 7) and unseen donors in mobilized peripheral CD34+ HSPCs. Official metric: cell-wise Pearson correlation on Kaggle private leaderboard.

### B3 Tier A Leaderboard (2 papers + `BM-0366` rank-only; **zero linear parametric arm benchmarked**)

| Source (CID) | Split / Scope | Method / Entry | Model Class | Official Pearson *R* | Uncertainty / Notes |
|---|---|---|---|---:|---|
| Lance et al. 2026 (`BM-0089`, bioRxiv `10.64898/2026.02.24.707614`) | Official CITE-seq private test (day 7, all donors) | **O2C1** (`senkin13 and tmp`; 1st CITE-seq, 2nd overall) | `hybrid_or_ensemble` (LGBM + 2 NNs) | **0.85** (ablation re-run **0.8477**) | Single MSE NN `0.8463`, cosine NN `0.8466`; dropping LGBM + raw counts drops to `0.8436` (outside top 100!) |
| Lance et al. 2026 (`BM-0089`) | Official CITE-seq private test (ablation) | **Simple 2-layer NN on SVD** (± 0–5-hop network features) | `nonlinear_parametric` | **0.8407** (+0–5-hop: **0.8428**) | Network propagation adds only +0.25% |
| Lance et al. 2026 (`BM-0089`) | Official CITE-seq private test | **NeurIPS 2021 top model** (`Guanlab - dengkw`, RBF-KRR) | `nonlinear_parametric` | **0.83** | Previous competition winner re-evaluated on B3 |
| Lance et al. 2026 (`BM-0089`) | Official CITE-seq private test | **kNN regression baseline** | `neighbour_based` | **0.82** | Simple neighbour baseline; **no linear parametric baseline (Ridge/OLS/LASSO) was benchmarked** |
| `BM-0318` (IEEE MAPR 2023) | Official Kaggle overall (CITE-seq + Multiome combined) | **1st / 2nd / 3rd / 4th place** | `hybrid_or_ensemble` / `nonlinear_parametric` | Private: **0.7757 / 0.7739 / 0.7735 / 0.7731** (Public: 0.8142–0.8158) | Shows severe public-to-private temporal/donor shift (~0.04 drop); `BM-0089` notes O2C1 fell from rank 2 public to rank 133 private under poor CV |
| Wen et al. 2023 (`BM-0366`, `scMoFormer`) | Official Kaggle private leaderboard | **scMoFormer** (no ensemble) | `nonlinear_parametric` | Rank **24/1221** (Top 2%, silver; numeric score not printed) | Quantitative CITE-seq table uses Tier B simulated day-4 split (no linear arm) |

**B3 takeaway:** The official 2026 competition results preprint (`BM-0089`, 27,000+ submissions from 1,602 competitors) reveals two major methodological findings: (1) **cell-wise Pearson *R* compresses the entire leaderboard into a 0.03 band** (`0.82` kNN → `0.83` RBF-KRR → `0.8407` 2-layer NN → `0.85` winning LGBM+NN ensemble), where a 0.004 drop separates top-1 from outside top-100; and (2) **no linear parametric baseline (Ridge/OLS) was benchmarked in the organisers' CITE-seq evaluation**, even though grey-literature Kaggle winner repos (e.g., 1st-place overall `shu65`) relied heavily on SVD/PCA + Ridge blends for temporal generalization.

---

## Tier B Summary (Same Benchmark Dataset, Authors' Own Split or Metric — 32 Papers; Never Pooled with Tier A)

| Benchmark Dataset | # Tier B Papers | Papers with Both Linear & Non-Linear Arms | Key Direction / Takeaway |
|---|---:|---|---|
| **B1 (CPTAC breast/ovarian)** | **8** (`BM-0001`, `BM-0010`, `BM-0015`, `BM-0017`, `BM-0021`, `BM-0030`, `BM-0032`, `BM-0123`) | 6 (`BM-0001` Arnaout 2026; `BM-0010`; `BM-0015` Srivastava 2022; `BM-0017` 2022; `BM-0032` Cranney 2024; `BM-0123` 2019; `BM-0030` Proteomizer compares MLP vs mRNA proxy only) | Mixed & metric-sensitive: `BM-0017` (13 models, 20 datasets) confirms classical linear ≈ non-linear (`baselineEN` won 6/20 datasets) while proxy stacking drives +~15% *r*; Arnaout 2026 OLS > RF (`0.64` vs `0.58`); Srivastava 2022 EN = RF (`0.599`); `BM-0123` shows metric flip (RF leads *r*, LASSO leads NRMSE) |
| **B2 (NeurIPS 2021 BMMC)** | **22** (`BM-0061`, `BM-0172`, `BM-0173`, `BM-0174`, `BM-0176`, `BM-0179`, `BM-0182`, `BM-0183`, `BM-0266`, `BM-0271`, `BM-0292`, `BM-0305`, `BM-0312`, `BM-0313`, `BM-0350`, `BM-0357`, `BM-0362`, `BM-0368`, `BM-0392`, `BM-0444`, `BM-0447`, `BM-0522`) | Mostly non-linear-only comparisons (18/22 omit a fitted linear RNA→ADT arm; `BM-0061` *VCBench* 2026 shows 4/5 single-cell foundation models + ridge decoder trail a simple mean-celltype baseline `0.152`, with only `TranscriptFormer` `0.232` ahead under contamination caveat) | Confirms severe benchmark fragmentation: 22 papers reuse the B2 BMMC dataset with custom splits/metrics instead of scoring on the official 1,000-cell GEX2ADT test split |
| **B3 (Kaggle 2022 CD34+ HSPC)** | **2** (`BM-0534` CrossmodalNet; `BM-0516` BioXArena-Pro; plus `BM-0271` also uses HSPC) | 1 (`BM-0534` CrossmodalNet: `0.593` vs default Ridge `0.560` / OLS `0.559` on random split; OOD day-3 `0.564` vs `0.535`) | Official day-7 labels were hidden on Kaggle, forcing post-competition studies onto custom day-4/day-3 splits |
