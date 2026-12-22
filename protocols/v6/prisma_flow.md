# PRISMA-style flow (v6), numbers verified from files

Sources and checks: `handoff/v6/SEARCH_APPENDIX.md`. Figure: `docs/fig_flow.png` (made by `scripts/fig_flow.py`).
Main path (left): Step 1 + Step 3, which feed the evidence base. Side path (right): Step 2 bridge, which does not feed the shortlist.

```
IDENTIFICATION
+-----------------------------------------------+   +-----------------------------------------------+
| Step 1 PubMed: 43 queries, 63 runs            |   | Europe PMC snowball: 26 seeds                 |
| (2026-11-08/09) 3,752 hits, 2,423 retrieved   |   | (2026-11-08) 2,939 linked                     |
| -81 in KB, -356 cross-query dup. => 1,986 new |   | => 2,806 new                                  |
+----------------------+------------------------+   +----------------------+------------------------+
                       +-------------------+--------------------------------+
                                           v
                    +-------------------------------------------+
                    | Step 1 candidates 4,792 rows              |
                    | = 4,791 unique (1 duplicate PMID)         |
                    +---------------------+---------------------+
SCREENING (title/abstract, one LLM screener)
                                          v
                    +-------------------------------------------+      +--------------------------------+
                    | Tag pool A: c2 (protein target) yes or    |      | Step 3 replan PubMed: 6 queries|
                    | unclear, not a review         n = 359     |      | (2026-11-10) 214 hits          |
                    +---------------------+---------------------+      | => 136 new unique   (pool B)   |
                                          |                            +---------------+----------------+
                                          +------------------+-----------------------+
                                                             v
                                   +-----------------------------------------+
                                   | LLM tagging, title+abstract  n = 495     |
                                   +--------------------+--------------------+
                                                        |--> target_is_protein_abundance != yes: 325
                                                        v
                                   +-----------------------------------------+
                                   | protein-abundance target = yes  n = 170  |
                                   +--------------------+--------------------+
                                                        |--> data type other / not stated: 15
                                                        v
ELIGIBILITY                        +-----------------------------------------+
                                   | SHORTLIST n = 155                        |
                                   | (142 Step 1 [88 query, 54 snowball],     |
                                   |  13 Step 3; bulk 113, sc 37, both 5)     |
                                   +--------------------+--------------------+
                                                        |--> full text not obtained / not read: 26
                                                        v
                                   +-----------------------------------------+
                                   | Full text read into schema  n = 129      |
                                   +--------------------+--------------------+
                                                        |--> not relevant: 43
                                                        v
INCLUDED                           +-----------------------------------------+
                                   | Relevant n = 86 (32 fully, 54 partly)    |
                                   | bulk 50, single-cell 34, both 2          |
                                   +-----------------------------------------+
```

## Earlier Step 1 frame (kept as history; superseded by the shortlist)

```
5,104 rows (4,791 search + 313 knowledge base)
  -> excluded at abstract 2,015 [X1 677 (+4 combined), X2 658, X3 517 (+2), X4 49, X5 7, X7 101]; untagged 1
  -> passed 3,088
  -> full text assessed 171 -> no full text 54 / read 117
  -> core 16 -> hand-check demotion 1 -> strict core 15  (guard value: script stops unless 15)
```

## Side path: Step 2 bridge search (does NOT feed the shortlist)

```
PubMed, 17 queries (2026-11-09), 25,684 summed hits
  -> 22,866 unique (Branch 1 19,998; Branch 2 2,868) + Step-1 pool re-screened 4,791
  -> pass 1 (flash) 27,657 screened; excluded B1 17,833 / B2 2,472 / prev 3,891
  -> pass 2 (pro) on 3,134 non-excluded (2,165 / 396 / 573)
  -> full-text candidates B1 664, B2 171
  -> read B1 613 (no open full text 51), B2 151 (no open full text 20)
  -> B1 unclear tier excluded 254
  -> included B1 359 (163 core, 196 supporting), B2 151 (5 core, 146 supporting)
```
