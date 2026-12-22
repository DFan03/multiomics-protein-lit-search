## Overview: what feeds the final evidence set

| Stage | Date | Feeds the 155 shortlist / 129-record inventory? |
|---|---|---|
| Step 1: 43 PubMed queries + Europe PMC snowball (4,791 unique records) | 2026-11-08/09 | **Yes.** 142 of 155 shortlisted records come from `search/screened.jsonl` |
| Step 1 knowledge-base pool (313 bib entries) | before 2026-11-08 | **No.** The tagging pool for the shortlist was drawn from `search/screened.jsonl` only |
| Step 2 bridge search, Branch 1 and Branch 2 (22,866 records) | 2026-11-09 | **No.** The shortlist was built only from `handoff/replan/tag_all.jsonl` + `tag_search2.jsonl`. Eight shortlisted records are also in the bridge included sets (7 B1, 1 B2), but they entered through Step 1. No PMID in `docs/REVIEW_DRAFT_v5.md` is included only through the bridge |
| Step 3 replan PubMed search (6 queries, 136 new records) | 2026-11-10 | **Yes.** 13 of 155 shortlisted records. This search is **not mentioned** in draft v5 section 4 |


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
