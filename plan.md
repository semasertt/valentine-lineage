# Project plan and status

*Evaluating lineage link prediction with Valentine* · Group 6 · state on **05.12.2026**

This file says where the project stands and who does what until the end. The Kanban picture of the same plan is
[`docs/kanban_m5.png`](docs/kanban_m5.png) (made by `docs/kanban.py`).

## Milestones

| # | Milestone | Due | Status | Where |
|---|---|---|---|---|
| 1 | Topic, literature, team | 26.10 | ✅ done | course document |
| 2 | Dataset, exploratory analysis | 09.11 | ✅ done (10/10) | `notebooks/01_eda.ipynb`, `docs/eda_report.pdf` |
| 3 | Tools, pre-processing | 16.11 | ✅ done (pre-processing 0/3 → dataset replaced by benchmark v2, see below) | `notebooks/02_tools_intro.ipynb`, `notebooks/03_preprocessing.ipynb` |
| 4 | First iteration of experiments | 30.11 | ✅ done (9.5/10) | `notebooks/04_experiments.ipynb` |
| 5 | Second iteration + **draft report** | **14.12** | 🟡 experiments on benchmark v2 done; report, slides open | `notebooks/05_second_iteration.ipynb`, `docs/report/` |
| 6 | Final presentation | 11-18.01 | ⬜ | |
| – | Final report + final code | 11-18.01 | ⬜ | |

## Milestone 5: what is done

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

**Draft report** (`docs/report/report.tex`): its Data and Results sections still describe the original CSV exports
(30 links). On 05.12 it got two new draft sections (3.1 why we replaced the data, 7.1 mistakes and lessons) and
orange TODO boxes that say what to change for benchmark v2 (task list below).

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

## Milestone 5: what is left (due 14.12)

Team: **Sema** (code), **Alessandro** (report), **Achraf** (presentation). Start with `git pull`.

### Who edits which file

Only the owner changes a file. If you find a mistake in someone else's file, tell the owner (group chat), do not fix
it yourself: this way nobody overwrites another person's work and we get no merge conflicts.

| Owner | Files and pages they change | Everyone else |
|---|---|---|
| **Sema** | `src/`, `notebooks/`, `results/`, `docs/figures/` (made by the notebooks), `benchmark_v2/`, `README.md`, `plan.md`, `docs/kanban.py`, `docs/kanban_m5.png`, `docs/eda_report.pdf` | read only |
| **Alessandro** | `docs/report/report.tex`, `docs/report/refs.bib`, `docs/report/pipeline.tex`, `docs/report_draft.pdf`; course document: **Milestone 2 and 3** fields | read only |
| **Achraf** | the Milestone 5 slides (Google Slides, not in the repo); course document: **Milestone 5** fields | read only |

Commit only your own files (`git add <your files>`, never `git add -A`), and run `git pull` before you start and
before you push.

### Do the report and the presentation have to wait for the code?

**No, start today.** All results on benchmark v2 are final and in the repo: `results/*.csv`, the figures
`docs/figures/pre_*`, `exp_*`, `it2_*`, the outputs of notebooks 03-05, the tables above and
`benchmark_v2/README.md`. The EDA figures of v2 (`docs/figures/eda_*`) are in the repo too (05.12). Sema's
remaining tasks check the text and the reproducibility; they only change a number if they find a bug, and then she
writes it in the group chat at once.

### The story the report and the slides tell

The report and the slides follow the same order, so the teacher sees the whole project, including what went wrong:
(1) problem and reference paper; (2) first data (the paper's CSV exports) and what we did with it (EDA,
pre-processing, first iteration); (3) **what was wrong with that data and why we replaced it** (table above);
(4) benchmark v2: how it is built and checked; (5) first and second iteration on v2; (6) comparison with the paper;
(7) mistakes, lessons and limitations. The report draft has this structure: Section 3.1 and Section 7.1 are first
drafts, and every place that still needs work is an **orange TODO box** that says what to change and where the
number comes from.

### Sema: code and notebooks

| # | Task | Details | Due |
|---|---|---|---|
| S1 | EDA of benchmark v2 | `01_eda.ipynb` was re-run on v2 on 05.12 (new `eda_*` figures). Rewrite its markdown text for v2 (it still describes the old 3 splits) and send the main outcomes to Alessandro. | 08.12 |
| S2 | Reproducibility | From the repo only: delete `data/processed/` and `results/column_scores_*`, run 03 → 04 → 05 (matching about 50 min per name variant, run it overnight) and compare with the committed `results/*.csv`. | 09.12 |
| S3 | Leak and overlap check in 03 | Show `leak_check()` (0 leaks) and the train/held-out overlap (`mark_seen_in_train`) in `03_preprocessing.ipynb`, as a short section. | 09.12 |
| S4 | README | Check that every number in `README.md` is the v2 one and add the "why we replaced the data" story in two sentences. | 09.12 |
| S5 | Kanban | Move cards in `docs/kanban.py`, run `python docs/kanban.py`, commit `docs/kanban_m5.png`. | 13.12 |

### Alessandro: draft report (`docs/report/report.tex` → `docs/report_draft.pdf`)

Work through the orange `\todo{...}` boxes in `report.tex` (search for `\todo`); each one names its task (A1-A4)
and where the numbers come from. Delete a box when it is done; the submitted PDF must have none.

| # | Task | Details | Due |
|---|---|---|---|
| A1 | Section 3 (Data) | Rewrite for benchmark v2 from `benchmark_v2/README.md` (splits, tasks, how it is generated, validation against the originals). Check and finish the **draft Section 3.1** (why we replaced the data). | 10.12 |
| A2 | Sections 5-6 (Setup, Results) | All numbers and tables from `results/*.csv` and the table "Milestone 5: what is done" above; the figures in `docs/figures/` are already v2. Add the results per task (selection / join / union) from notebook 05, section 5. | 10.12 |
| A3 | Section 7 (Discussion) | New limitations (emulator instead of SQL Server, naming-convention direction); check and finish the **draft Section 7.1** (mistakes and lessons). Abstract, introduction and conclusions with the v2 numbers. | 11.12 |
| A4 | PDF and course document | Build the PDF (Overleaf, see "Building the report"), copy to `docs/report_draft.pdf`. Course document: Milestone 2 "chosen datasets" (add benchmark v2), Milestone 3 pre-processing bullets (v2 numbers). | 11.12 |

### Achraf: Milestone 5 presentation

| # | Task | Details | Due |
|---|---|---|---|
| P1 | Slides | Follow the slide list below. **New slide after the recap: "Why we changed the dataset"** (table above) and one slide on benchmark v2 (how it is built and validated). | 12.12 |
| P2 | Figures and numbers | Only the v2 figures in `docs/figures/` and the v2 numbers (table above, `results/*.csv`). | 12.12 |
| P3 | Course document, Milestone 5 | Put the presentation link in the Milestone 5 field. | 13.12 |

Suggested slides (same story as the report): (1) recap of the problem and of the first iteration; (2) **why we
changed the dataset** (problems of the original exports); (3) benchmark v2: 81 scenarios, 205 links, validated
against the originals; (4) the four questions of the second iteration; (5) table names on/off; (6) combining
aggregations and matchers (stacking); (7) direction of a link and its caveat; (8) results by scenario type
(`it2_03_scenarios.png`); (9) final numbers vs. the first iteration (`it2_02_progress.png`) and vs. the paper;
(10) mistakes, lessons and limitations (report Section 7.1); (11) next steps.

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
join and union sources that give only one or two columns to a wide table.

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
