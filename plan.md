# Project plan and status

*Evaluating lineage link prediction with Valentine* · Group 6 · state on **05.12.2026**

This file is the plan until the end of the project: where we stand, the headings of the report and the slides,
who does what and when. Team from now on: **Sema** (code), **Alessandro** (report), **Achraf** (presentation).
Kanban: [`docs/kanban_m5.png`](docs/kanban_m5.png) (made by `docs/kanban.py`).

## Milestones

| # | Milestone | Due | Status | Where |
|---|---|---|---|---|
| 1 | Topic, literature, team | 26.10 | ✅ done | course document |
| 2 | Dataset, exploratory analysis | 09.11 | ✅ done (10/10) | `notebooks/01_eda.ipynb`, `docs/eda_report.pdf` |
| 3 | Tools, pre-processing | 16.11 | ✅ done (pre-processing 0/3 → dataset replaced by benchmark v2) | `notebooks/02_tools_intro.ipynb`, `notebooks/03_preprocessing.ipynb` |
| 4 | First iteration of experiments | 30.11 | ✅ done (9.5/10) | `notebooks/04_experiments.ipynb` |
| 5 | Second iteration + **draft report** + presentation | **14.12** | ✅ submitted | `notebooks/05_second_iteration.ipynb`, `docs/report_draft.pdf` |
| 6 | **Final presentation** | **11-18.01** | ✅ submitted 05.12 (tag `milestone-6`) | `docs/Valentine for Data Lineage Discovery - Milestone 6.pptx` |
| – | **Final report + final code** | **11-18.01** | ✅ submitted 05.12 (tag `milestone-6`) | `docs/Final_Report.pdf`, whole repository |

Links for the course document (Milestone 6, final report, code) are in the README section
[Milestone 6 deliverables](README.md#-milestone-6-deliverables).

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

## Final model (Milestone 6, C5-C8 done on 05.12)

`notebooks/06_final_model.ipynb`, code in `src/features.py` and `src/rddl.py`, metrics in
`results/metrics_final.csv`, figures `docs/figures/fin_*.png`. **Material for report 6.3 and slide 13.**

One learned model (gradient boosting, chosen by cross-validation on train) on pair features that use **no table
names**: value containment in both directions and their difference, table sizes, the catalog flag "base table of
the original schema", each score compared with the other candidates of the same target, and Valentine's 24 scores.

| system (held-out: test + multi) | PR-AUC | AUROC | Hits@1 | Hits@3 | MRR |
|---|---|---|---|---|---|
| value containment (no Valentine) | 0.32 | 0.89 | 0.58 | 0.92 | 0.75 |
| first iteration (Jaccard distance + mean) | 0.20 | 0.85 | 0.54 | 0.85 | 0.70 |
| second iteration (stacking + type direction, uses names) | 0.41 | 0.95 | 0.77 | 0.96 | 0.87 |
| final model without Valentine | 0.78 | 0.99 | 0.86 | 0.98 | 0.92 |
| **final model with Valentine** | **0.82** | **0.99** | **0.88** | **0.96** | **0.93** |

1. **C5 direction:** 205 of 205 directions right without the naming convention.
2. **C6 stability:** fitted on any one split, PR-AUC 0.78-0.91 on the others; bootstrap 95 % interval 0.76-0.87
   (second iteration 0.34-0.50).
3. **Ablation:** most useful are the catalog flag (0.70 without it) and the table sizes (0.77 without); Valentine
   adds about 0.04 PR-AUC (0.78 -> 0.82); Valentine's scores alone in the same model give 0.41.
4. **C7 per task:** every task improves; selections and joins with transformations 0.95-1.00 PR-AUC; unions with
   transformations stay hardest (0.63-0.64).
5. Threshold from out-of-fold train scores: held-out precision 0.71, recall 0.75 (145 predicted links).
   Hits@10 against 50 / 100 negatives: 0.99 / 0.99.
6. **C8 RDDL:** predicted links written as `rddl:tableDerivedFrom` triples (`results/predicted_lineage.ttl`); a
   SPARQL query with `rddl:tableDerivedFrom+` finds 77 % of the true upstream tables with 75 % precision.
7. C4: rerunning the matching reproduces the second-iteration numbers (0.41 / 0.87).

These are the final numbers (C9): they are frozen and used in the final report and slides, both submitted on
05.12 with the code under the tag `milestone-6`.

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

## Report: headings and what goes under them (Alessandro)

The report tells the project **from start to end**: what we wanted, what we did first, what went wrong, how we
fixed it, how we improved it, what came out. Use exactly these headings; they follow the grading of the final report
(introduction, related work, datasets, method, evaluation strategy, outcomes). Where the material is: last column.

**How far:**
- **Now → 11.12 (Milestone 5 draft):** write every heading marked **M5**.
- **After the numbers freeze on 22.12 → 08.01 (final report):** write the headings marked **final**, and update the
  numbers in Abstract, 6.4 and 8.

| Heading | What goes under it | When | Material |
|---|---|---|---|
| **Abstract** | problem, our question, data (benchmark v2), method, main numbers, main conclusion (about 150 words) | M5 draft, final numbers after 22.12 | this file, "Where we stand" |
| **1 Introduction** | what data lineage is and why missing links matter; our goal: can Valentine find them without training?; contributions (bullet list) | M5 | README "About the project" |
| **2 Related work** | | M5 | `docs/report/refs.bib` |
| 2.1 Data lineage as link prediction | RDDL ontology, PROV-O, CSVW, GNN of Dutkiewicz et al. | M5 | |
| 2.2 Lineage from metadata | transformer approach of Brzeski and Roman | M5 | |
| 2.3 Schema matching and Valentine | schema-based vs. instance-based matchers, Valentine, Magneto | M5 | |
| **3 Datasets** | | M5 | |
| 3.1 First data: the paper's CSV exports | what they contain (3 splits, 30 links), what our EDA showed (Milestone 2) | M5 | `docs/eda_report.pdf` |
| 3.2 Problems we found | our mistakes and the errors in the exports (0/3 in Milestone 3), as a list | M5 | section "Why we replaced the original data" |
| 3.3 Benchmark v2 | how it is generated from the scenario scripts, how it was validated, statistics (splits, tasks, links), EDA on v2 | M5 | `benchmark_v2/README.md`, `notebooks/01_eda.ipynb`, `eda_*.png` |
| **4 Method** | | M5 | `notebooks/04`, `05`, `pipeline.pdf` |
| 4.1 Pipeline overview | the pipeline figure, one paragraph | M5 | |
| 4.2 Valentine matchers | the six configurations | M5 | |
| 4.3 From column scores to table scores | max, top3, mean, coverage | M5 | |
| 4.4 Combining matchers | hybrid mean/max, average, stacking | M5 | |
| 4.5 Direction of a link | score, rows, object type, catalog | M5 | |
| **5 Evaluation strategy** | | M5 | |
| 5.1 Splits and protocol | train for every choice, test + multi held-out | M5 | |
| 5.2 Metrics | PR-AUC, AUROC, Hits@k, MRR, precision/recall at a threshold; why not accuracy | M5 | |
| 5.3 Baselines | random, table names, value containment | M5 | |
| 5.4 Comparison with the paper | what can and cannot be compared, Hits@10 against sampled negatives | M5 | |
| **6 Results** | | | |
| 6.1 First iteration | results table, PR-AUC grid figure, errors | M5 | `results/metrics_baselines.csv`, `exp_*.png` |
| 6.2 Second iteration: improvements | names on/off, mean/max, stacking, direction, results per task | M5 | `results/metrics_second_iteration.csv`, `it2_*.png` |
| 6.3 Final improvements | Sema's C5-C8 (direction without names, stacking stability, per-task table, RDDL triples) | **final** (after 22.12) | Sema's "Final numbers" in this file |
| 6.4 Comparison with the paper | table next to the GNN results | M5, final numbers after 22.12 | notebooks 04 §7, 05 §6 |
| **7 Discussion** | | M5 | |
| 7.1 How the project developed: mistakes and lessons | each milestone in order: what we did, what went wrong, what we changed | M5 | course document (feedback), git history |
| 7.2 Limitations | emulator instead of SQL Server, naming-convention direction, table level only | M5 | |
| **8 Conclusions and future work** | answer to the question of the introduction, main numbers, next steps | M5 draft, final after 22.12 | |
| **References** | every entry cited in the text | M5 | `refs.bib` |

`report.tex` already has most of these headings and older text from Milestone 5; rename and reorder it to this
list. The orange `\todo{...}` boxes in it say which old numbers are wrong for benchmark v2.

## Presentation: slide titles (Achraf)

Same order as the report. **Milestone 5 (13.12):** the slides marked **M5**, about 12-15 minutes.
**Final (08.01):** all slides, about 20.

| # | Slide title | When | Report heading |
|---|---|---|---|
| 1 | Valentine for data lineage discovery (title, team) | M5 | |
| 2 | The problem: missing lineage links | M5 | 1 |
| 3 | Our goal and question | M5 | 1 |
| 4 | Background: RDDL + GNN vs. schema matching | M5 | 2 |
| 5 | Our first data and what the EDA showed | M5 | 3.1 |
| 6 | What went wrong (our mistakes, problems of the data) | M5 | 3.2 |
| 7 | The fix: benchmark v2 | M5 | 3.3 |
| 8 | Method: our pipeline | M5 | 4 |
| 9 | How we evaluate | M5 | 5 |
| 10 | First iteration: values beat names | M5 | 6.1 |
| 11 | Improvements: stacking and direction | M5 | 6.2 |
| 12 | Results per task | M5 | 6.2 |
| 13 | Final improvements | **final** | 6.3 |
| 14 | Comparison with the paper | M5, final numbers after 22.12 | 6.4 |
| 15 | Mistakes and lessons | M5 | 7.1 |
| 16 | Limitations | M5 | 7.2 |
| 17 | Conclusions and take-home message | M5, final after 22.12 | 8 |
| 18 | Questions | M5 | |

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
| **1: Milestone 5** | now → **13.12** | Draft report (headings marked M5) and the Milestone 5 slides (slides marked M5). Sema finishes the checks C1-C4. |
| break | 14.12 | Milestone 5 due. Read the teacher's feedback and add it to this plan. |
| **2: final code** | 15.12 → **22.12** | Sema: improvements C5-C8. **22.12: numbers freeze**: Sema posts the final numbers in the group chat and in this file. |
| **2: final report and slides** | 15.12 → **08.01** | Alessandro and Achraf write the parts marked final (report 6.3, slide 13) and update the numbers after the freeze. |
| final checks | **09.01** | Rehearsal of the presentation, review of report and code, fresh-clone run. |
| submit | **10.01** | One day before the earliest date (11.01). |

## Tasks

### Sema: code

| # | Task | Details | Phase | Due |
|---|---|---|---|---|
| C1 | EDA text for v2 | `01_eda.ipynb` runs on v2 (05.12); rewrite its markdown, which still describes the old splits; check that the `eda_*` figures are readable (many objects). | 1 | 08.12 (done 05.12) |
| C2 | Leak and overlap check in 03 | Short section in `03_preprocessing.ipynb`: `leak_check()` (0 leaks) and `mark_seen_in_train` (no chain shared between train and held-out). | 1 | 09.12 (done 05.12) |
| C3 | README for v2 | Every number from v2; two sentences on why we replaced the data; how to regenerate benchmark v2 (`duckdb`, `sqlglot` in `requirements.txt`). | 1 | 09.12 (done 05.12) |
| C4 | Reproducibility | Fresh clone, run 03 → 04 → 05 (matching about 50 min per name variant, overnight), compare with the committed `results/*.csv`. | 1 | 11.12 |
| C5 | Direction without the naming convention | Direction signal from information a real database has (object type from the catalog, creation order of the objects, row counts); compare with the type-order rule. | 2 | 20.12 (done 05.12) |
| C6 | Stability of stacking | Cross-split check: fit on `multi`, test on `train` (and other pairs of splits). | 2 | 20.12 (done 05.12) |
| C7 | Results per task like the paper | Table per task (selection / join / union × no / linear / non-linear transformation) from `benchmark_v2/scenarios.csv`, next to Table 3 of the paper. | 2 | 20.12 (done 05.12) |
| C8 | Semantic Web part | Write the predicted links as RDDL `tableDerivedFrom` triples (rdflib) and show one SPARQL query over them (optional, but fits the course). | 2 | 21.12 (done 05.12) |
| C9 | **Numbers freeze** | Final results of C5-C8 in `results/`, figures in `docs/figures/`, a "Final numbers" section in this file, message in the group chat. | 2 | **22.12** |
| C10 | Final code | All notebooks run top to bottom without errors, README final, tag `final`. | 2 | 09.01 |

### Alessandro: report (`docs/report/report.tex`)

| # | Task | Details | Phase | Due |
|---|---|---|---|---|
| A1 | Headings | Rename and reorder `report.tex` to the headings of "Report: headings and what goes under them". | 1 | 08.12 |
| A2 | M5 sections | Write every heading marked **M5**; remove the orange `\todo{...}` boxes as you go. | 1 | 11.12 |
| A3 | Draft PDF and course document | Build `docs/report_draft.pdf` (Overleaf); course document Milestone 2 (add benchmark v2) and Milestone 3 (v2 numbers). | 1 | 11.12 |
| A4 | Feedback of Milestone 5 | Apply the teacher's comments on the draft. | 2 | 20.12 |
| A5 | Final sections | Write 6.3 and update Abstract, 6.4 and 8 with the frozen numbers (22.12). | 2 | 05.01 |
| A6 | Polish for the grading | Every figure and table referenced and captioned, every reference cited, formatting consistent, spelling. | 2 | 08.01 |
| A7 | Final PDF | `docs/report_final.pdf`, link in the course document (Final report). | 2 | 10.01 |

### Achraf: presentation

| # | Task | Details | Phase | Due |
|---|---|---|---|---|
| P1 | Milestone 5 slides | The slides marked **M5** in "Presentation: slide titles". | 1 | 12.12 |
| P2 | Course document, Milestone 5 | Presentation link in the Milestone 5 field. | 1 | 13.12 |
| P3 | Final slides | Add slide 13, update 14 and 17 with the frozen numbers (22.12) and the Milestone 5 feedback. | 2 | 08.01 |
| P4 | Rehearsal | Timed run-through with the team; who presents which part. | 2 | 09.01 |
| P5 | Course document, Milestone 6 | Presentation link in the Milestone 6 field. | 2 | 10.01 |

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
