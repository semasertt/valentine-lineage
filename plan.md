# Project plan and status

*Evaluating lineage link prediction with Valentine* · Group 6 · state on **05.12.2026**

This file says where the project stands and who does what until the end. The Kanban picture of the same plan is
[`docs/kanban_m5.png`](docs/kanban_m5.png).

## Milestones

| # | Milestone | Due | Status | Where |
|---|---|---|---|---|
| 1 | Topic, literature, team | 26.10 | ✅ done | course document |
| 2 | Dataset, exploratory analysis | 09.11 | ✅ done (10/10) | `notebooks/01_eda.ipynb`, `docs/eda_report.pdf` |
| 3 | Tools, pre-processing | 16.11 | ✅ done (pre-processing 0/3: data fixed on 05.12, see below) | `notebooks/02_tools_intro.ipynb`, `notebooks/03_preprocessing.ipynb` |
| 4 | First iteration of experiments | 30.11 | ✅ done (9.5/10) | `notebooks/04_experiments.ipynb` |
| 5 | Second iteration + **draft report** | **14.12** | 🟡 experiments and draft report done, presentation open | `notebooks/05_second_iteration.ipynb`, `docs/report/` |
| 6 | Final presentation | 11-18.01 | ⬜ | |
| – | Final report + final code | 11-18.01 | ⬜ | |

## Milestone 5: what is done

> Numbers in this section are from 26.11, before the data fix. New numbers: `results/*.csv` (task S4 updates them).

**Second iteration of experiments** (`notebooks/05_second_iteration.ipynb`, code in `src/combination.py` and
`src/scenarios.py`). All four next steps of Milestone 4 are tested; held-out results (test + multi):

| system | PR-AUC | AUROC | Hits@1 | Hits@3 | MRR |
|---|---|---|---|---|---|
| first iteration (Jaccard distance + mean) | 0.21 | 0.86 | 0.40 | 0.73 | 0.59 |
| hybrid mean/max aggregation | 0.20 | 0.84 | 0.40 | 0.73 | 0.60 |
| average of 6 matchers | 0.21 | 0.85 | 0.40 | 0.87 | 0.64 |
| stacking (logistic regression on all scores, C by CV on train) | 0.25 | 0.86 | 0.40 | 0.93 | 0.65 |
| **stacking + object-type direction (final)** | **0.36** | **0.92** | **0.60** | **0.93** | **0.76** |

Key findings:

1. **Table names on/off:** no effect. COMA, Cupid and Jaccard give identical scores with raw, base and neutral
   names; Similarity Flooding and Distribution-based change by < 0.01 PR-AUC. Our results are not inflated by the
   benchmark's naming.
2. **Hybrid mean/max:** no gain. Pure `max` is bad; any share of `mean` gives the `mean` result.
3. **Stacking** (logistic regression on the 24 matcher × aggregation scores, fitted on train): PR-AUC 0.21 → 0.25,
   Hits@3 0.73 → 0.93. Only 11 training positives, so treat it as indicative.
4. **Direction:** the score gets 18/30 directions right, the object type order (base table < view < table < temp <
   final) 29/30. Demoting reverse pairs raises PR-AUC to 0.36. **Caveat:** the order comes from the benchmark's
   naming convention; a catalog-only prior (base tables first) barely helps.
5. **Scenario types:** joins (single-column lookup sources such as `Shippers`) and bridged links are the hardest,
   like the join tasks in the paper. Final system: Hits@3 = 1.0 for "fewer rows" and "same rows" links.
6. Paper-style Hits@10 against 50 / 100 sampled negatives: 0.88 / 0.75 (first iteration 0.74 / 0.53).

**Draft report** (`docs/report/report.tex` → `docs/report_draft.pdf`, LaTeX, 9 pages): abstract,
1 Introduction, 2 Related work, 3 Data, 4 Method (with the pipeline figure), 5 Experimental setup, 6 Results (first
iteration, second iteration, comparison with the paper), 7 Discussion and limitations, 8 Conclusions, 13 checked
references. For the final report (January) it needs a review by the whole team.

**Kanban:** `docs/kanban_m5.png`.

## Data fix after the Milestone 3 feedback (05.12, done)

The teacher gave **0/3 for pre-processing** in Milestone 3 and said that our data has oddities. Sema checked the data
**together with an AI assistant (Claude)**: the AI found the problems, wrote the fixes in `src/` and re-ran the
notebooks 03 → 04 → 05; Sema reviewed and committed them. What was wrong and what changed:

| Problem | Before | After | Where |
|---|---|---|---|
| Leaking ID columns: `tempHighValue.LineageID` = `FinalHighValueReport.ParentLineageID` (all 419 values) tell the matcher which tables are linked | only `GlobalID`/`ParentGID` removed (8 columns) | `LineageID`/`ParentLineageID` removed too (11 columns); new `leak_check()` finds **0** leaks after cleaning | `src/preprocessing.py` |
| True links missing from the exported log: `Products`/`Suppliers → vwProductSupplierMatch → TableSupplyChainStaging` were labelled `unlogged` and counted as **negatives** | 30 links, 78 `unlogged` pairs | **33 links** (27 direct, 3 bridged, 3 recovered from `lineage/src/SQL_scripts/join/scenario4.sql`), 0 `unlogged` pairs | `src/lineage_data.py` (`RECOVERED_LINKS`) |
| Mislabelled column: `multi/TableFulfillmentLeads.CustomerID` holds order IDs | kept as it was | renamed to `OrderID` (only if ≥ 95 % of its values are order IDs) | `src/preprocessing.py` (`fix_mislabelled_columns`) |
| Empty TargetIDs in the `multi` lineage log (`OrderDetailsDummy → OrderSummary`) | 829 empty | 0 empty (filled from the source table) | `src/lineage_data.py` (`repair_log_targets`) |
| Train/held-out overlap: the chain `Customers/Orders/Shippers → vwOrderFulfillment → TableFulfillmentLeads` is in `train` and `multi` | not visible | new column `seen_in_train` in `pairs.csv` (4 held-out links) | `src/preprocessing.py` (`mark_seen_in_train`) |

**Effect on the results (held-out, final system):** PR-AUC 0.36 → 0.35, AUROC 0.92 → 0.92, Hits@1 0.60 → 0.60,
Hits@3 0.93 → 0.87, MRR 0.76 → 0.75. The conclusions do not change, and the leak did not inflate our results. All
tables in `results/` and figures in `docs/figures/` are already regenerated. **Numbers written in texts (README,
report, notebook markdown, course document, the section above) are still the old ones**: updating them is the
work below.

## Milestone 5: what is left (due 14.12)

Team: **Sema** (code), **Alessandro** (report), **Achraf** (presentation). Start with `git pull`. Everyone works
in parallel from today: the new numbers and figures are already in the repo; only Sema's extra result (task S3)
comes later, on 09.12. Kanban: [`docs/kanban_m5.png`](docs/kanban_m5.png) (made by `docs/kanban.py`).

### Sema: code and notebooks

| # | Task | Details | Due |
|---|---|---|---|
| S1 | Re-run `01_eda.ipynb` | The EDA loads the data through `lineage_data.py`, so its counts change (33 links, no `unlogged` pairs). Re-run it, then fix numbers in its markdown and in `docs/eda_report.pdf` only if they are wrong now. | 08.12 |
| S2 | Update numbers in the notebook texts | `04_experiments.ipynb` and `05_second_iteration.ipynb` were re-run, but their markdown still says e.g. "30 links", "0.36", "29/30 directions". Read each output and fix the text next to it; also the hard-coded first line of the outcomes table in 05. | 08.12 |
| S3 | Held-out result without the overlap | In `05_second_iteration.ipynb` add one table: final system on test + multi **without** the pairs where `pairs.seen_in_train` is true. Send the numbers to Alessandro and Achraf. | 09.12 |
| S4 | README and this plan | Update the result tables of `README.md` (sections "Experiments" and "Second iteration") and "Milestone 5: what is done" above from `results/*.csv`; add one line about the data fix to the README pre-processing section. | 09.12 |
| S5 | Kanban | Move cards in `docs/kanban.py`, run `python docs/kanban.py`, commit `docs/kanban_m5.png`. | 13.12 |

### Alessandro: draft report (`docs/report/report.tex` → `docs/report_draft.pdf`)

| # | Task | Details | Due |
|---|---|---|---|
| A1 | Section 3 (Data): data quality | Add a paragraph and a small table on the five fixes (use the table at the top of this section). Change "30 links" to "33 links (27 direct, 3 bridged, 3 recovered from the scenario SQL)". | 10.12 |
| A2 | Section 6 (Results): new numbers | Update Tables 3–5 from `results/metrics_baselines.csv`, `results/metrics_second_iteration.csv`, `results/metrics_ranking.csv`; the figures in `docs/figures/` are already new. Check every number in the text (search for 0.36, 0.93, 0.76, 30, 11 positives → 14). | 10.12 |
| A3 | Section 7 (Limitations) | Add: (1) train and multi share one lineage chain (give S3's numbers); (2) the train/test log records only ~64 rows per link, so we use table-level lineage only; (3) 3 links come from the scenario SQL, not from the log. | 11.12 |
| A4 | Build the PDF | Overleaf or locally (see "Building the report" below), copy to `docs/report_draft.pdf`, commit. | 11.12 |
| A5 | Course document, Milestone 3 | Fix the bullets: 12 → 15 non-data columns removed (8 → 11 lineage IDs), 30 → 33 evaluable links, add the mislabelled-column fix and the leak check. | 11.12 |

### Achraf: Milestone 5 presentation

| # | Task | Details | Due |
|---|---|---|---|
| P1 | Slides | Follow the slide list below. **New slide after the recap: "Data fixes after feedback"** with the before/after table of this section and the effect on the results. | 12.12 |
| P2 | Figures and numbers | Use only the new `docs/figures/it2_*.png` and `exp_*.png` and the new numbers (table above; S3's result from 09.12). | 12.12 |
| P3 | Course document, Milestone 5 | Put the presentation link in the Milestone 5 field. | 13.12 |

Suggested slides: (1) recap of the problem and of the first iteration; (2) **data fixes after feedback**; (3) the
four questions of the second iteration; (4) table names on/off; (5) combining aggregations and matchers (stacking);
(6) direction of a link (Table 4) and its caveat; (7) results by scenario type (Figure 3); (8) final numbers vs.
the first iteration (`it2_02_progress.png`) and vs. the paper (Table 5); (9) limitations and next steps.

### Together

| Task | Who | Due |
|---|---|---|
| Review report and slides together (30 min) | All | 12.12 |
| Submit Milestone 5 (one day before the deadline) | All | 13.12 |

## After Milestone 5

| Task | Owner | Due |
|---|---|---|
| Optional: write the predicted links as `tableDerivedFrom` triples into the RDDL knowledge graph (rdflib) | Achraf | 21.12 |
| Final report: review and extend the draft (graded on references, figures, tables, sections, formatting) | All | 11.01 |
| Final presentation | All | 11.01 |
| Reproducibility check from a fresh clone, README cleanup | Sema | 11.01 |

Open research points that could go into the final report: a direction signal that needs only catalog
information (creation time), a cross-split check of the stacking weights (train on multi, test on train), and the
bridged links over dropped temporary tables.

## How to run

```
# once: clone this repo, clone dudenzz/lineage inside it, create .venv, pip install -r requirements.txt (README)
cd notebooks
jupyter notebook          # run 03 -> 04 -> 05 in this order
```

`05_second_iteration.ipynb` needs the cached column scores for three table-name variants. If
`results/column_scores_*.csv.gz` are missing, run once (about 2 minutes each):

```
cd src
python matching.py --names raw
python matching.py --names neutral
python matching.py --names base
```

On Windows PowerShell without activating the environment: `..\.venv\Scripts\python.exe matching.py --names raw`.

## Building the report

The report is LaTeX: `docs/report/report.tex`, bibliography `docs/report/refs.bib`, pipeline figure
`docs/report/pipeline.tex`, other figures from `docs/figures/`.

* **Overleaf (easiest):** upload `docs/report/` and `docs/figures/` keeping the folder structure (`report.tex`
  uses `\graphicspath{{../figures/}{./}}`), compile `pipeline.tex` once, then `report.tex` with pdfLaTeX + BibTeX.
* **Locally:** `cd docs/report`, then `pdflatex pipeline`, `pdflatex report`, `bibtex report`,
  `pdflatex report`, `pdflatex report`, and copy `report.pdf` to `docs/report_draft.pdf`.

## Note for the course document

The Milestone 1 entry for the Magneto paper links to the Valentine paper (IEEE 9458921). The correct reference is
PVLDB 18(8): 2681-2694, 2025, <https://doi.org/10.14778/3742728.3742757>.
