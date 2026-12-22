# Inventory extraction (one paper -> one JSON file)
Read the full text file given. Fill ONLY what the text states; otherwise "not stated". Every non-trivial value needs a short verbatim quote (<=25 words) from the text with the section/table name.
Fields:
- pmid, title
- is_relevant: does the paper predict/impute a protein-level measurement from other omics/data layers with a model? (yes/no/partly + one line why)
- data_type: bulk | single_cell | both
- datasets: list of {name, version/accession, n_samples_or_cells, public: yes/no}
- input_layers, target (which proteins, how many, how measured e.g. TMT/CITE-seq ADT)
- methods_linear: list (e.g. ridge, lasso, linear regression, PLS, CCA); methods_nonlinear: list (NN, RF, GBM, kernel, VAE, diffusion...)
- baselines_in_paper: which compared methods and whether run by the authors or numbers copied
- baseline_tuning: tuned (describe) | defaults | not stated
- split: type (random_rows | by_sample/patient | by_cell_batch | by_dataset/external | cross-validation | none) + sizes; leakage risks seen (quote)
- metric: name + how computed (per-protein vs per-cell/sample, Pearson/Spearman/RMSE...)
- uncertainty: seeds/repeats, SD/SE/CI, significance test (quote) or not stated
- key_result: the headline numbers that compare linear vs non-linear (table/figure id), or "no comparison"
- direction: nonlinear_better | linear_better | within_uncertainty | not_reported | no_comparison
- same_benchmark_as: any named benchmark/challenge (NeurIPS 2021 Open Problems, Kaggle CITE, CPTAC DREAM...) or other papers reusing the same test set
- comparability_tier (per RUBRIC at handoff/replan/RUBRIC.md): A | B | C + one-line reason
- concerns: list of problems noticed (weakness categories: benchmark design, untuned baseline, self-benchmark, leakage/split, metric choice, no external test)
Return JSON only in the file; final chat reply: status word line (DONE/DONE_WITH_CONCERNS/BLOCKED) + <=3 lines.
