# Project plan and status

*Evaluating lineage link prediction with Valentine* · Group 6 · state on **05.12.2026**

This file is the plan until the end of the project: where we stand, the story that the report and the presentation
tell, who does what and when. Team from now on: **Sema** (code), **Alessandro** (report), **Achraf** (presentation).
Kanban: [`docs/kanban_m5.png`](docs/kanban_m5.png) (made by `docs/kanban.py`).

## Milestones

| # | Milestone | Due | Status | Where |
|---|---|---|---|---|
| 1 | Topic, literature, team | 26.10 | ✅ done | course document |
| 2 | Dataset, exploratory analysis | 09.11 | ✅ done (10/10) | `notebooks/01_eda.ipynb`, `docs/eda_report.pdf` |
| 3 | Tools, pre-processing | 16.11 | ✅ done (pre-processing 0/3 → dataset replaced by benchmark v2) | `notebooks/02_tools_intro.ipynb`, `notebooks/03_preprocessing.ipynb` |
| 4 | First iteration of experiments | 30.11 | ✅ done (9.5/10) | `notebooks/04_experiments.ipynb` |
| 5 | Second iteration + **draft report** + presentation | **14.12** | 🟡 experiments on v2 done; draft report and slides open (phase 1) | `notebooks/05_second_iteration.ipynb`, `docs/report/` |
| 6 | **Final presentation** | **11-18.01** | ⬜ phase 2 | slides |
| – | **Final report + final code** | **11-18.01** | ⬜ phase 2 | `docs/report/`, whole repository |

How the final work is graded (course document): **report** 20 points (references 2, figures 3, tables 2,
introduction 1, related work 1, datasets 2, method 2, evaluation strategy 2, outcomes 1, formatting 2, on time 2);
**presentation** 10 (content 6, completeness 2, on time 2); **code** 20 (reproducibility 2, README 2, structure 1,
overall 15).

## Where we stand (05.12): results on benchmark v2

**New dataset (benchmark v2, Yiğit, 28.11).** After the feedback to change the dataset we regenerated the benchmark
from the paper's scenario scripts (`benchmark_v2/`, see its README): three splits with 27 scenarios each (selection,
join and union tasks), 205 evaluable links and 8,594 candidate pairs instead of 30 and 842. All notebooks now run on
it; the versions presented in Milestones 3 and 4 are tagged `milestone-3` and `milestone-4`. The branch
`benchmark-v2` was merged into `main` on 05.12.

**Second iteration of experiments** (`notebooks/05_second_iteration.ipynb`, code in `src/combination.py` and
`src/scenarios.py`). All four next steps of Milestone 4 are tested; held-out results (test + multi, 137 links):

| system | PR-AUC | AUROC | Hits@1 | Hits@3 | MRR |
|---|---|---|---|---|---|
| first iteration (Jaccard distance + mean) | 0.20 | 0.85 | 0.54 | 0.85 | 0.70 |
| hybrid mean/max aggregation | 0.20 | 0.85 | 0.54 | 0.85 | 0.70 |
| average of 6 matchers | 0.20 | 0.80 | 0.67 | 0.90 | 0.79 |
| stacking (logistic regression on all scores, C by CV on train) | 0.24 | 0.88 | 0.64 | 0.93 | 0.79 |
| stacking + catalog direction | 0.30 | 0.91 | 0.64 | 0.93 | 0.79 |
| **stacking + object-type direction (final)** | **0.41** | **0.94** | **0.77** | **0.96** | **0.87** |

Key findings:

1. **Table names on/off:** no effect. COMA and Jaccard give identical scores with raw, base and neutral names;
   Cupid changes 16 of 8,594 pair scores; Similarity Flooding and Distribution-based change by < 0.01 PR-AUC.
2. **Hybrid mean/max:** no consistent gain (the weight chosen on train for Jaccard is pure `mean`).
3. **Stacking** (logistic regression on the 24 matcher x aggregation scores, fitted on train, 68 positives):
   PR-AUC 0.20 -> 0.24, Hits@3 0.85 -> 0.93.
4. **Direction:** the score gets 129 of 205 directions right, the object type order (base table < view < table <
   temp < final) all 205. Demoting reverse pairs raises PR-AUC to 0.41. **Caveat:** the order comes from the
   benchmark's naming convention; a catalog-only prior (base tables first) already gives 0.30.
5. **Baseline:** a hand-written value-containment score (PR-AUC 0.32) beats every single Valentine matcher (at most
   0.20); only the combined system with the direction signal goes beyond it.
6. **Scenario types:** joins and unions where a source gives one or two columns to a wide table are the hardest
   (Hits@3 0.52 in the final system); selections reach Hits@3 = 1.0; bridged links are easy on benchmark v2
   (Hits@1 0.96).
7. Paper-style Hits@10 against 50 / 100 sampled negatives: 0.93 / 0.79 (first iteration 0.70 / 0.53).

## Why we replaced the original data

The teacher gave **0/3 for pre-processing** in Milestone 3, said that our data has oddities and asked us to change
the dataset. Two checks found the same problems in the paper's CSV exports (`lineage/csv/train`, `csv/test`,
`results_csv/multi_scenario`):

* Yiğit's regeneration and its validation against the originals (`benchmark_v2/README.md`, 28.11);
* Sema's data check **with an AI assistant (Claude)** on 05.12 (commits `779a39c`, `cab61e1`), which tried to repair
  the old exports in the loader before benchmark v2 was merged.

| problem in the original exports | what benchmark v2 does |
|---|---|
| some scenario cursors stopped after 63 rows (`TableFulfillmentLeads`: 63 of 830 rows), the log of train/test covers only those rows | every scenario runs completely |
| 3 links of `join/scenario4.sql` (`Products`/`Suppliers → vwProductSupplierMatch → TableSupplyChainStaging`) are written by the script but missing from the exported log, so true links were counted as negatives | complete log, generated with the scripts |
| tracking IDs under several names (`GlobalID`, `ParentGID`, `LineageID`, `ParentLineageID`) copied between tables give away the links | still removed in pre-processing; `leak_check()` (added 05.12) finds **0** leaks in v2 |
| `multi/TableFulfillmentLeads.CustomerID` holds order IDs; 829 empty TargetIDs in the `multi` log | not present |
| byte literals and broken encoding in text, rows split at line breaks (`Employees`) | clean UTF-8, line breaks replaced |
| only join scenarios, 30 evaluable links, no union | all 9 tasks (selection, join, union × 3 transformations), 205 links, task label per object (`scenarios.csv`) |

The code of the 05.12 check stays in `src/` because it is generic and still runs on v2 (`leak_check`,
`fix_mislabelled_columns`, `repair_log_targets`, `mark_seen_in_train`); `RECOVERED_LINKS` is empty for v2.

## The story: one order for the report and the presentation

The report and the slides tell the project **from start to end, step by step**, in the same order, so the teacher
sees what we wanted, what we did, what went wrong, how we fixed it and what came out. *Ready* means: all material is
in the repository today, write it now. *Phase 2* means: it waits for Sema's code work and its numbers (freeze
**22.12**).

| # | Step of the story | Report section | Slides | Material | Status |
|---|---|---|---|---|---|
| 1 | **Goal**: what lineage is, why missing links matter, our question (can Valentine find them without training?) | 1 Introduction | 1-2 | report §1, README "About the project" | ready |
| 2 | **Background**: the RDDL + GNN paper, Valentine and its matchers | 2 Related work | 3 | report §2, `refs.bib` | ready |
| 3 | **First plan and first data**: the paper's CSV exports, what the EDA showed (Milestone 2) | 3.1 | 4 | `docs/eda_report.pdf`, tag `milestone-3` | ready |
| 4 | **First pipeline and first results** on the old data (Milestones 3-4), in short | 3.1 / 7.1 | 5 | Milestone 4 slides, tag `milestone-4` | ready |
| 5 | **What went wrong**: our mistakes and the problems of the old data (0/3 for pre-processing) | 3.2 | 6 | section "Why we replaced the original data" below | ready |
| 6 | **The fix: benchmark v2**: built from the paper's scenario scripts, validated against the originals | 3.3 | 7-8 | `benchmark_v2/README.md`, EDA on v2 (`notebooks/01_eda.ipynb`, `eda_*.png`) | ready |
| 7 | **Method**: pipeline from column scores to ranked table links | 4 Method | 9 | report §4, `pipeline.pdf` | ready |
| 8 | **Evaluation strategy**: splits, train-only choices, metrics, baselines | 5 Setup | 10 | report §5 (TODO boxes) | ready |
| 9 | **First iteration on v2**: values beat names, value baseline beats single matchers | 6.1 | 11 | `results/metrics_baselines.csv`, `exp_*.png` | ready |
| 10 | **Improvements, second iteration**: names on/off, mean/max, stacking, direction, results per task | 6.2 | 12-15 | `results/metrics_second_iteration.csv`, `it2_*.png`, notebook 05 | ready |
| 11 | **Improvements for the final**: catalog-only direction, cross-split stacking, per-task table like the paper, RDDL triples | 6.3 | 16-17 | Sema's tasks C5-C8 | **phase 2** (22.12) |
| 12 | **Comparison with the paper** | 6.4 | 18 | notebook 04 §7, notebook 05 §6 | ready (final numbers 22.12) |
| 13 | **Mistakes, lessons, limitations** | 7 Discussion | 19 | report §7 and §7.1 (draft) | ready |
| 14 | **Conclusion and future work** | 8 Conclusions | 20 | everything above | final wording after 22.12 |

**Rule for numbers:** take them only from `results/*.csv`, the notebook outputs and this file, never from memory or
from the old report. Until 22.12 the numbers of steps 9-10 are final; step 11 gets its numbers on 22.12.

## Who edits which file

Only the owner changes a file. If you find a mistake in someone else's file, tell the owner (group chat), do not fix
it yourself: this way nobody overwrites another person's work and we get no merge conflicts.

| Owner | Files and pages they change | Everyone else |
|---|---|---|
| **Sema** | `src/`, `notebooks/`, `results/`, `docs/figures/` (made by the notebooks), `benchmark_v2/`, `requirements.txt`, `README.md`, `plan.md`, `docs/kanban.py`, `docs/kanban_m5.png` | read only |
| **Alessandro** | `docs/report/report.tex`, `docs/report/refs.bib`, `docs/report/pipeline.tex`, `docs/report_draft.pdf`, final report PDF; course document: **Milestone 2, 3** and **Final report** fields | read only |
| **Achraf** | the slides of Milestone 5 and of the final presentation (Google Slides, not in the repo); course document: **Milestone 5** and **Milestone 6** fields | read only |

Commit only your own files (`git add <your files>`, never `git add -A`), and run `git pull` before you start and
before you push. A figure that is missing or wrong: ask Sema, she makes it in a notebook.

## Timeline

| Phase | Dates | Goal |
|---|---|---|
| **1: Milestone 5** | now → **13.12** | Draft report on v2 (steps 1-10, 12-13 of the story) and the Milestone 5 presentation (same steps). Sema finishes the checks C1-C4. |
| break | 14.12 | Milestone 5 due. Read the teacher's feedback and add it to this plan. |
| **2: final code** | 15.12 → **22.12** | Sema: improvements C5-C8. **22.12: numbers freeze**: Sema posts the final numbers in the group chat and in this file. |
| **2: final report and slides** | 15.12 → **08.01** | Alessandro and Achraf add step 11, update steps 12 and 14 with the frozen numbers, polish. |
| final checks | **09.01** | Rehearsal of the presentation, review of report and code, fresh-clone run. |
| submit | **10.01** | One day before the earliest date (11.01). |

## Tasks

### Sema: code

| # | Task | Details | Phase | Due |
|---|---|---|---|---|
| C1 | EDA text for v2 | `01_eda.ipynb` runs on v2 (05.12); rewrite its markdown, which still describes the old splits; check that the `eda_*` figures are readable (many objects). | 1 | 08.12 |
| C2 | Leak and overlap check in 03 | Short section in `03_preprocessing.ipynb`: `leak_check()` (0 leaks) and `mark_seen_in_train` (no chain shared between train and held-out). | 1 | 09.12 |
| C3 | README for v2 | Every number from v2; two sentences on why we replaced the data; how to regenerate benchmark v2 (`duckdb`, `sqlglot` in `requirements.txt`). | 1 | 09.12 |
| C4 | Reproducibility | Fresh clone, run 03 → 04 → 05 (matching about 50 min per name variant, overnight), compare with the committed `results/*.csv`. | 1 | 11.12 |
| C5 | Direction without the naming convention | Direction signal from information a real database has (object type from the catalog, creation order of the objects, row counts); compare with the type-order rule. | 2 | 20.12 |
| C6 | Stability of stacking | Cross-split check: fit on `multi`, test on `train` (and other pairs of splits). | 2 | 20.12 |
| C7 | Results per task like the paper | Table per task (selection / join / union × no / linear / non-linear transformation) from `benchmark_v2/scenarios.csv`, next to Table 3 of the paper. | 2 | 20.12 |
| C8 | Semantic Web part | Write the predicted links as RDDL `tableDerivedFrom` triples (rdflib) and show one SPARQL query over them (optional, but fits the course). | 2 | 21.12 |
| C9 | **Numbers freeze** | Final results of C5-C8 in `results/`, figures in `docs/figures/`, a "Final numbers" section in this file, message in the group chat. | 2 | **22.12** |
| C10 | Final code | All notebooks run top to bottom without errors, README final, tag `final`. | 2 | 09.01 |

### Alessandro: report (`docs/report/report.tex`)

Phase 1 is driven by the orange `\todo{...}` boxes in `report.tex` (A1-A4, each says what to change and where the
number comes from); delete a box when it is done, the submitted PDF must have none.

| # | Task | Details | Phase | Due |
|---|---|---|---|---|
| A1 | Data (steps 3, 5, 6) | Section 3 in story order: 3.1 first data and EDA, 3.2 what was wrong (draft exists), 3.3 benchmark v2 (from `benchmark_v2/README.md`). | 1 | 10.12 |
| A2 | Setup and results (steps 8-10, 12) | Sections 5-6 with the v2 numbers and figures (TODO boxes). | 1 | 10.12 |
| A3 | Introduction, discussion, conclusions (steps 1, 13, 14) | Abstract and introduction with the goal and the v2 numbers; Section 7 limitations; check the draft 7.1 "mistakes and lessons". | 1 | 11.12 |
| A4 | Draft PDF and course document | Build `docs/report_draft.pdf` (Overleaf); course document Milestone 2 (add benchmark v2) and Milestone 3 (v2 numbers). | 1 | 11.12 |
| A5 | Feedback of Milestone 5 | Apply the teacher's comments on the draft. | 2 | 20.12 |
| A6 | Improvements (step 11) | New Section 6.3 from Sema's C5-C8 and the frozen numbers; update 6.4, abstract and conclusions. | 2 | 05.01 |
| A7 | Polish for the grading | Every figure and table referenced and captioned, references checked (each one cited), evaluation strategy explicit, formatting consistent, spelling. | 2 | 08.01 |
| A8 | Final PDF | `docs/report_final.pdf`, link in the course document (Final report). | 2 | 10.01 |

### Achraf: presentation

| # | Task | Details | Phase | Due |
|---|---|---|---|---|
| P1 | Milestone 5 slides | Steps 1-10, 12, 13 of the story (one or two slides each, table above), focus on step 5 "what went wrong" and step 10 "improvements". | 1 | 12.12 |
| P2 | Figures and numbers | Only v2 figures from `docs/figures/` and v2 numbers (`results/*.csv`, this file). | 1 | 12.12 |
| P3 | Course document, Milestone 5 | Presentation link in the Milestone 5 field. | 1 | 13.12 |
| P4 | Final presentation | Extend the Milestone 5 slides to the full story (add step 11, final numbers in steps 12 and 14, feedback of Milestone 5); about 20 slides, clear take-home message on the last slide. | 2 | 08.01 |
| P5 | Rehearsal | Timed run-through with the team; who presents which part. | 2 | 09.01 |
| P6 | Course document, Milestone 6 | Presentation link in the Milestone 6 field. | 2 | 10.01 |

### Together

| Task | Who | Due |
|---|---|---|
| Review draft report and Milestone 5 slides (30 min) | All | 12.12 |
| Submit Milestone 5 | All | 13.12 |
| Final review of report, slides and code; rehearsal | All | 09.01 |
| Submit final report, presentation and code | All | 10.01 |

## How to run

```
# once: clone this repo (benchmark_v2/ is included), create .venv, pip install -r requirements.txt (README)
cd notebooks
jupyter notebook          # run 03 -> 04 -> 05 in this order
```

`05_second_iteration.ipynb` needs the cached column scores for three table-name variants. If
`results/column_scores_*.csv.gz` are missing, run once (on benchmark v2 about 50 minutes each, Cupid is the slowest):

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
