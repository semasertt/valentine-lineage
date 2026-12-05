<div align="center">

# 🔗 Valentine for Data Lineage Discovery

**Can a schema-matching tool find the missing links between database tables?**

Semantic Web course project · 2026

![Python](https://img.shields.io/badge/python-3.12%20|%203.13%20|%203.14-blue)
![Valentine](https://img.shields.io/badge/valentine-1.1-orange)
![Platform](https://img.shields.io/badge/platform-Windows%20|%20macOS%20|%20Linux-lightgrey)
![Status](https://img.shields.io/badge/status-submitted%20(milestone%206)-brightgreen)

**Milestone 6:** [📄 Final report (PDF)](docs/Final_Report.pdf) · [📊 Presentation (PPTX)](<docs/Valentine for Data Lineage Discovery - Milestone 6.pptx>) · [📓 Final model notebook](notebooks/06_final_model.ipynb)

</div>

---

## 📑 Contents

1. [About the project](#-about-the-project)
2. [Background](#-background)
3. [Data](#-data)
4. [Requirements](#-requirements)
5. [Installation](#-installation)
6. [Verify the installation](#-verify-the-installation)
7. [Exploratory analysis](#-exploratory-analysis)
8. [Tools and pre-processing](#-tools-and-pre-processing)
9. [Experiments and first results](#-experiments-and-first-results)
10. [Second iteration and draft report](#-second-iteration-and-draft-report)
11. [Final model](#-final-model)
12. [Milestone 6 deliverables](#-milestone-6-deliverables)
13. [Project structure](#-project-structure)
14. [Troubleshooting](#-troubleshooting)
15. [Roadmap](#-roadmap)
16. [References](#-references)

---

## 🎯 About the project

In real databases, tables and views are constantly **derived** from other tables: they are copied, filtered, joined or transformed. This chain of "what came from where" is called **data lineage**, and it is rarely documented.

```
Customers ─┐
Orders ────┼──► vw_OrderFulfillment ──► Table_FulfillmentLeads ──► ##TempAtRisk ──► Final_AtRiskLog
Shippers ──┘
```

When a link in this chain is missing (**broken lineage**), it is hard to trace errors, audit data or know what breaks when a table changes.

**Goal of this project:** evaluate how well **[Valentine](https://delftdata.github.io/valentine/)**, an open-source column matching library, can recover missing lineage links. We compare it with the knowledge-graph + graph-neural-network approach of the *Relational Database Data Lineage Ontology* paper, using the same Northwind-based data.

| | Reference paper | This project |
|---|---|---|
| Data | Northwind + lineage scenarios | same |
| Method | DB → knowledge graph → GNN link prediction | Valentine column matching |
| Output | "table B is derived from table A" | same |
| Metrics | Precision, Recall, AUC, Hits@10 | same (+ AUROC, MRR) |

## 📚 Background

### Valentine

Valentine takes two tables and scores how likely each pair of columns is to correspond. It offers two families of matchers:

| Matcher | Uses | Idea |
|---|---|---|
| `Coma` | names (+ values) | combines several name/structure similarities |
| `Cupid` | names | linguistic + structural similarity |
| `SimilarityFlooding` | names | similarity propagation over a graph |
| `JaccardDistanceMatcher` | values | overlap of the value sets |
| `DistributionBased` | values | similarity of value distributions |

- **Schema matching** asks whether the column *names* look alike (`CustomerID` ↔ `CustID`).
- **Data matching** asks whether the column *contents* look alike (`Country` ↔ `Region`, both containing *Germany, Sweden*).

### Reference paper

Dutkiewicz, Misiorek and Wrembel (Poznan University of Technology) model a relational database as a **knowledge graph** using their **RDDL ontology**, built on PROV-O and CSVW. They then predict missing `tableDerivedFrom` / `rowDerivedFrom` links with a **path-based Siamese GNN**.

## 🗄️ Data

Since Milestone 5 the project uses **benchmark v2** ([`benchmark_v2/`](benchmark_v2/README.md)), which we generated
ourselves from the scenario scripts of the authors' repository **[dudenzz/lineage](https://github.com/dudenzz/lineage)**:
Microsoft's Northwind database plus 81 scenarios of the paper's nine tasks (selection, join and union, each with no,
linear or non-linear transformations), with a `DataLineage` log as ground truth.

| Dataset | Folder | Content |
|---|---|---|
| train | `benchmark_v2/train` | Northwind + scenarios 1-3 of every task (68 evaluable links) |
| test | `benchmark_v2/test` | Northwind + scenarios 18-20 of every task (73 links) |
| multi | `benchmark_v2/multi` | Northwind + scenarios 4-6 of every task (64 links) |

How the data was generated without SQL Server, how it was checked against the original exports and how to
regenerate it is described in [`benchmark_v2/README.md`](benchmark_v2/README.md).

**Why we replaced the original exports.** Checking the data after Milestone 3 showed problems in the authors' CSV
exports: bookkeeping columns (`LineageID` / `ParentLineageID`) that give the links away, links missing from the log,
a mislabelled column, empty target IDs, one lineage chain that is in both `train` and `multi`, and only 30 evaluable
links in total. Benchmark v2 runs the same scenario scripts again, gives every split different scenarios and has 205
evaluable links; `notebooks/03_preprocessing.ipynb` checks that it has no leaking columns and no overlap between
`train` and the held-out splits. Regenerating it with the commands in `benchmark_v2/README.md` gives byte-identical files.

> Milestones 2-4 used the three ready-made CSV exports of the authors' repository (`csv/train`, `csv/test`,
> `results_csv/multi_scenario`; 30 evaluable links). The versions presented then are tagged `milestone-3` and
> `milestone-4`. To go back to the old data, point `LINEAGE_DIR` and `SPLITS` in `src/lineage_data.py` to the
> `lineage/` clone again.

## 🧰 Requirements

| Tool | Version | Why |
|---|---|---|
| [Python](https://www.python.org/downloads/) | **3.12, 3.13 or 3.14** | Valentine needs ≥ 3.12. On Windows/macOS 3.15 is not supported yet. |
| [Git](https://git-scm.com/downloads) | any recent | to clone the repositories |
| Disk space | ~1 GB | Python packages (~400 MB) + cached matching results; the authors' data repo (~180 MB) only if you regenerate benchmark v2 |

No database server is needed.

Check what you have:

```bash
py -0            # Windows: lists installed Python versions
python3 --version   # macOS / Linux
git --version
```

## ⚙️ Installation

The commands below are for **Windows (Command Prompt / CMD)**. macOS/Linux equivalents are given underneath.

### 1. Clone this repository

```cmd
cd /d C:\path\to\your\workspace
git clone https://github.com/semasertt/valentine-lineage.git
cd valentine-lineage
```

### 2. (Optional) Clone the data repository *inside* it

The notebooks read `benchmark_v2/`, which is part of this repository. The authors' repository is only needed to
regenerate benchmark v2 or to compare with the original exports:

```cmd
git clone https://github.com/dudenzz/lineage.git
```

This creates a `lineage\` folder (ignored by git).

### 3. Create and activate a virtual environment

```cmd
py -3.13 -m venv .venv
.venv\Scripts\activate.bat
```

The prompt now starts with `(.venv)`. **Activate it every time you open a new terminal.**

<details>
<summary>PowerShell / macOS / Linux</summary>

```powershell
# PowerShell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

```bash
# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
```
</details>

### 4. Install the packages

```cmd
python -m pip install --upgrade pip
pip install -r requirements.txt
```

This installs Valentine together with its dependencies (NLTK, PuLP + CBC solver, POT, RapidFuzz…), plus pandas, scikit-learn, networkx, matplotlib, Jupyter and HiGHS (`highspy`, a fallback solver for Valentine's Distribution-based matcher, see `src/matching.py`).

Valentine downloads a few NLTK resources the first time it runs. If that fails (e.g. behind a proxy), download them once by hand:

```cmd
python -m nltk.downloader punkt_tab omw-1.4 stopwords wordnet
```

## ✅ Verify the installation

Run this one-liner. It matches two tiny tables with Valentine:

```cmd
python -c "import pandas as pd; from valentine import valentine_match; from valentine.algorithms import Coma; a=pd.DataFrame({'CustomerID':['ALFKI','BERGS'],'Country':['Germany','Sweden']}); b=pd.DataFrame({'CustID':['ALFKI','BERGS'],'Region':['Germany','Sweden']}); m=valentine_match([a,b],Coma(use_instances=True)); [print(p.source_column,'<->',p.target_column,round(s,2)) for p,s in m.items()]"
```

Expected output:

```
CustomerID <-> CustID 1.0
Country <-> Region 0.5
```

`Country ↔ Region` is found although the names differ, because the **values** are the same. That is exactly the signal we want to use for lineage.

## 📊 Exploratory analysis

The exploratory analysis (Milestone 2) is in [`notebooks/01_eda.ipynb`](notebooks/01_eda.ipynb). It is committed with its outputs, so you can read it on GitHub without running anything. Since Milestone 5 it runs on benchmark v2 (the version on the original exports is tagged `milestone-3`).

To run it yourself (virtual environment active):

```cmd
cd notebooks
jupyter notebook 01_eda.ipynb
```

Or open the file in VS Code and pick the `.venv` interpreter as kernel. *Run All* takes about 30 seconds and rewrites the figures in [`docs/figures/`](docs/figures/).

| Part | What it shows |
|---|---|
| 1. Basic analysis | objects per split, sizes, column types, missing values, data-quality issues, lineage graphs |
| 2. Specific analysis | how much shared values (data matching) and similar column names (schema matching) separate true lineage links from other table pairs |
| 3. Main outcomes | the key numbers in one table |

The loading and cleaning code is in [`src/lineage_data.py`](src/lineage_data.py) and the measures in [`src/eda.py`](src/eda.py). The two-page summary of the results is [`docs/eda_report.pdf`](docs/eda_report.pdf).

## 🧪 Tools and pre-processing

Milestone 3. The tools we use and why:

| Tool | Used for | Why this tool |
|---|---|---|
| **Valentine 1.1** | column matching: the method we evaluate | open-source library with both matcher families: schema-based (COMA, Cupid, Similarity Flooding) and instance-based (Jaccard, Distribution-based); the EDA showed that both signals are present in the data |
| **pandas / NumPy** | loading, cleaning, candidate pairs | Valentine works on pandas DataFrames; the benchmark is a set of CSV files |
| **NetworkX** | ground truth: lineage graph, bridging over temporary tables, pair labels | the lineage log is a directed graph |
| **scikit-learn** | Precision, Recall, PR-AUC, AUROC | the metrics of the baseline paper; Hits@k and MRR are implemented on top |
| **Matplotlib** | figures for the reports | |
| **Jupyter, VS Code** | notebooks committed with their outputs | readable on GitHub without running anything |
| **Git, GitHub, GitHub Projects** | code repository and Kanban board | |

Two notebooks belong to this milestone:

| Notebook | What it does |
|---|---|
| [`notebooks/02_tools_intro.ipynb`](notebooks/02_tools_intro.ipynb) | basic use of Valentine (matching two tables, one-to-one matches, the five matchers on a renamed column, column scores → table score), NetworkX (lineage graph, bridging) and scikit-learn (evaluating a ranking, Hits@k, MRR) |
| [`notebooks/03_preprocessing.ipynb`](notebooks/03_preprocessing.ipynb) | the pre-processing: repairs broken rows, removes images and lineage bookkeeping IDs (`GlobalID`, which leaks the links), normalises values, builds the 205 evaluable links and the 8,594 labelled candidate table pairs, prepares the table-name variants |

The pre-processing code is in [`src/preprocessing.py`](src/preprocessing.py). Running `03_preprocessing.ipynb` (about 45 seconds) writes the cleaned tables and `pairs.csv` to `data/processed/` (git-ignored); later notebooks read them with `preprocessing.load_processed()`.

## 🔬 Experiments and first results

Milestone 4. [`notebooks/04_experiments.ipynb`](notebooks/04_experiments.ipynb) runs Valentine on all 8,594 candidate pairs and evaluates the result. It needs the output of `03_preprocessing.ipynb`.

```cmd
cd notebooks
jupyter notebook 04_experiments.ipynb
```

The first run matches all pairs with all matchers (**about 15–50 minutes** on a laptop for the 8,594 pairs of benchmark v2, cached in `results/column_scores_raw.csv.gz`); later runs take a few minutes. The matching step can also be run from the command line:

```cmd
cd src
python matching.py                 # all matchers, raw table names
python matching.py --names neutral # table names on/off experiment (Milestone 5)
```

| Step | Code |
|---|---|
| 6 Valentine configurations (COMA schema / schema + instances, Cupid, Similarity Flooding, Jaccard, Distribution-based) × 8,594 ordered pairs | [`src/matching.py`](src/matching.py) |
| column scores → table-pair score (`max`, `top3`, `mean`, `coverage` of the best score per target column) | [`src/evaluation.py`](src/evaluation.py) |
| PR-AUC, AUROC, Hits@k, MRR; precision / recall at a threshold chosen on `train`; baselines; error analysis | [`src/evaluation.py`](src/evaluation.py) |

**Protocol.** Valentine is not trained. The configuration and the threshold are chosen on `train`; `test` + `multi` (137 of the 205 links) are reported as held-out.

**First results on benchmark v2 (held-out splits: 137 links, 5,514 pairs)**

| Method | PR-AUC | AUROC | Hits@1 | Hits@3 | MRR |
|---|---|---|---|---|---|
| random ranking | 0.03 | 0.50 | 0.03 | 0.09 | 0.12 |
| table-name similarity (no Valentine) | 0.06 | 0.55 | 0.14 | 0.27 | 0.25 |
| value containment (no Valentine) | **0.32** | **0.89** | 0.58 | **0.92** | 0.75 |
| Valentine COMA (schema) + mean | 0.14 | 0.69 | 0.29 | 0.57 | 0.46 |
| Valentine Distribution-based + mean | 0.18 | 0.82 | **0.69** | 0.89 | **0.79** |
| Valentine COMA (schema + instances) + mean | 0.20 | 0.79 | 0.60 | 0.79 | 0.72 |
| Valentine Jaccard distance + mean | 0.20 | 0.85 | 0.54 | 0.85 | 0.70 |
| Valentine COMA (schema + instances) + top3 (chosen on train) | 0.19 | 0.84 | 0.55 | 0.81 | 0.70 |

- **Values beat names**, as the EDA predicted; `mean` and `top3` are the best aggregations, `max` the worst.
- The configuration chosen on train (COMA with instances + `top3`) is within 0.02 PR-AUC of the best held-out
  configuration (Jaccard + `mean`).
- The hand-written value-containment baseline is **clearly better than every single Valentine matcher** (PR-AUC 0.32
  vs 0.20). Combining Valentine's matchers and adding a direction signal goes beyond it (second iteration: 0.41).
- At the train threshold: precision 0.24, recall 0.41 for the exact link. About half of the predicted pairs lie in a
  true lineage chain; the other errors are mostly *sibling* pairs (tables built from the same source) and pairs that
  share a small-integer key.
- The score hardly gives the direction (chosen configuration: 6 of 205 right, 177 ties). The lowest-scored links are
  sources that give one or two columns to a wide join or union table.
- The GNN of the reference paper is evaluated at row level on a knowledge graph, so the numbers are not directly
  comparable; section 7 of the notebook gives the closest comparison (Hits@10 against 50 sampled negatives: 0.73).

Figures: [`docs/figures/exp_*.png`](docs/figures/). Metric tables: `results/metrics_*.csv`.

## 🧩 Second iteration and draft report

Milestone 5. [`notebooks/05_second_iteration.ipynb`](notebooks/05_second_iteration.ipynb) tests the four next steps of the first iteration. It needs the cached column scores of all three table-name variants:

```cmd
cd src
python matching.py --names raw
python matching.py --names neutral
python matching.py --names base
```

| Question | Code | Answer (held-out) |
|---|---|---|
| Do table names make the task easier? | [`src/matching.py`](src/matching.py) | **no**: COMA and Jaccard give identical scores with raw, base and neutral names; Cupid differs in 16 of 8,594 pairs |
| Does mixing `mean` and `max` help join sources? | [`src/combination.py`](src/combination.py) | **no** consistent gain |
| Does combining matchers help? | [`src/combination.py`](src/combination.py) | stacking (logistic regression on all 24 scores, fitted on train): PR-AUC 0.20 → 0.24, Hits@3 0.85 → 0.93 |
| Can a second signal give the direction? | [`src/combination.py`](src/combination.py) | object type order: 205/205 directions right (score alone 129/205); PR-AUC → **0.41**, MRR → **0.87**; relies on the benchmark's naming (catalog-only prior: PR-AUC 0.30) |
| Which kinds of lineage are hard? | [`src/scenarios.py`](src/scenarios.py) | joins and unions where a source gives one or two columns to a wide table |

| System | PR-AUC | AUROC | Hits@1 | Hits@3 | MRR |
|---|---|---|---|---|---|
| first iteration (Jaccard distance + mean) | 0.20 | 0.85 | 0.54 | 0.85 | 0.70 |
| stacking | 0.24 | 0.88 | 0.64 | 0.93 | 0.79 |
| **stacking + type direction** | **0.41** | **0.94** | **0.77** | **0.96** | **0.87** |

Figures: [`docs/figures/it2_*.png`](docs/figures/). Metrics: `results/metrics_second_iteration.csv`.

The **draft technical report** of Milestone 5 is [`docs/report_draft.pdf`](docs/report_draft.pdf) (LaTeX source in [`docs/report/`](docs/report/)). The final report replaces it: [`docs/Final_Report.pdf`](docs/Final_Report.pdf).

## 🏁 Final model

Milestone 6. [`notebooks/06_final_model.ipynb`](notebooks/06_final_model.ipynb) replaces the second iteration's
rule-based direction (which relied on the benchmark's naming convention) by **one learned model on pair features
that use no table names** ([`src/features.py`](src/features.py)): value containment in both directions, table
sizes, the catalog flag "base table of the original schema", each score compared with the other candidates of the
same target, and Valentine's 24 scores. Gradient boosting is chosen over logistic regression by cross-validation
on `train`. It needs the cached column scores of `python matching.py --names raw` (about 15–50 minutes).

| System (held-out) | PR-AUC | AUROC | Hits@1 | Hits@3 | MRR |
|---|---|---|---|---|---|
| value containment (no Valentine) | 0.32 | 0.89 | 0.58 | 0.92 | 0.75 |
| first iteration (Jaccard distance + mean) | 0.20 | 0.85 | 0.54 | 0.85 | 0.70 |
| second iteration (stacking + type direction, uses names) | 0.41 | 0.95 | 0.77 | 0.96 | 0.87 |
| final model without Valentine | 0.78 | 0.99 | 0.86 | 0.98 | 0.92 |
| **final model with Valentine** | **0.82** | **0.99** | **0.88** | **0.96** | **0.93** |

- All 205 link directions are right without names; fitted on any one split the model reaches PR-AUC 0.78-0.91 on
  the others.
- Valentine adds about 0.04 PR-AUC to the other features; the catalog flag and the table sizes matter most.
- Every task of the paper improves in PR-AUC; unions with transformations stay the hardest (PR-AUC 0.63-0.64).
- **Semantic Web part** ([`src/rddl.py`](src/rddl.py)): the predicted links are written as RDDL
  `rddl:tableDerivedFrom` triples (`results/predicted_lineage.ttl`) and queried with SPARQL
  (`rddl:tableDerivedFrom+` for upstream / downstream lineage).

Figures: [`docs/figures/fin_*.png`](docs/figures/). Metrics: `results/metrics_final.csv`.

## 📦 Milestone 6 deliverables

The submitted version is the tag [`final`](https://github.com/semasertt/valentine-lineage/tree/final).

| Deliverable | Link |
|---|---|
| Final report (PDF, 11 pages) | [docs/Final_Report.pdf](https://github.com/semasertt/valentine-lineage/blob/final/docs/Final_Report.pdf) |
| Report source (HTML, printed to the PDF) | [docs/report/final_report.html](https://github.com/semasertt/valentine-lineage/blob/final/docs/report/final_report.html) |
| Final presentation (PPTX, 14 slides) | [Valentine for Data Lineage Discovery - Milestone 6.pptx](https://github.com/semasertt/valentine-lineage/blob/final/docs/Valentine%20for%20Data%20Lineage%20Discovery%20-%20Milestone%206.pptx) |
| Final model notebook | [notebooks/06_final_model.ipynb](https://github.com/semasertt/valentine-lineage/blob/final/notebooks/06_final_model.ipynb) |
| Code | [repository at `final`](https://github.com/semasertt/valentine-lineage/tree/final) |

### Reproduce all results

From a fresh clone with the virtual environment active (see [Installation](#-installation)), in this order:

```cmd
cd notebooks
jupyter nbconvert --to notebook --execute --inplace 03_preprocessing.ipynb
cd ..\src
python matching.py --names raw
python matching.py --names neutral
python matching.py --names base
cd ..\notebooks
jupyter nbconvert --to notebook --execute --inplace 04_experiments.ipynb 05_second_iteration.ipynb 06_final_model.ipynb
```

1. `03_preprocessing` writes the cleaned tables and candidate pairs to `data/processed/` (about 45 seconds).
2. Each matching run takes about 15–50 minutes and is cached in `results/`; `raw` is needed by notebooks 04–06,
   `neutral` and `base` only by notebook 05 (table names on/off).
3. Notebooks 04–06 then take a few minutes and rewrite the metric tables in [`results/`](results/) and the figures
   in [`docs/figures/`](docs/figures/).

The notebooks are committed with their outputs, so all results can also be read on GitHub without running anything.

Earlier milestones: [`milestone-3`](https://github.com/semasertt/valentine-lineage/tree/milestone-3),
[`milestone-4`](https://github.com/semasertt/valentine-lineage/tree/milestone-4), draft report of Milestone 5:
[docs/report_draft.pdf](docs/report_draft.pdf).

## 🗂️ Project structure

```
valentine-lineage/
├── README.md            ← you are here
├── plan.md              ← project plan, status and who does what
├── requirements.txt     ← Python packages
├── .gitignore
├── benchmark_v2/        ← the data: train/test/multi CSVs, generator and its README (Milestone 5)
├── docs/                ← reports, Kanban pictures
│   ├── report/          ← sources: draft report (LaTeX), final report (final_report.html)
│   ├── report_draft.pdf ← draft technical report (Milestone 5)
│   ├── Final_Report.pdf ← final report (Milestone 6)
│   ├── Valentine for Data Lineage Discovery - Milestone 6.pptx ← final presentation
│   └── figures/         ← figures produced by the notebooks
├── notebooks/
│   ├── 01_eda.ipynb            ← exploratory data analysis (Milestone 2)
│   ├── 02_tools_intro.ipynb    ← introduction to the tools (Milestone 3)
│   ├── 03_preprocessing.ipynb  ← pre-processing (Milestone 3)
│   ├── 04_experiments.ipynb    ← matching, evaluation, error analysis (Milestone 4)
│   ├── 05_second_iteration.ipynb ← combination, names on/off, direction, scenario types (Milestone 5)
│   └── 06_final_model.ipynb    ← pair features, learned model, stability, per task, RDDL + SPARQL (Milestone 6)
├── src/
│   ├── lineage_data.py  ← load the benchmark CSVs
│   ├── eda.py           ← overlap and name-similarity measures, ground truth
│   ├── preprocessing.py ← cleaning, candidate pairs, table names
│   ├── matching.py      ← runs the Valentine matchers on all pairs (cached)
│   ├── evaluation.py    ← table scores, metrics, baselines, error analysis
│   ├── combination.py   ← hybrid aggregation, matcher combination, stacking, direction
│   ├── scenarios.py     ← scenario type of every lineage link
│   ├── features.py      ← pair features and models of the final model
│   └── rddl.py          ← predicted links as RDDL triples, SPARQL queries
├── data/processed/      ← output of 03_preprocessing (git-ignored)
├── results/             ← metric tables and predicted_lineage.ttl (committed); column-score caches (git-ignored)
├── lineage/             ← authors' data repo, optional, only to regenerate benchmark_v2 (git-ignored)
└── .venv/               ← virtual environment (git-ignored)
```

## 🛠️ Troubleshooting

| Problem | Fix |
|---|---|
| `No suitable Python runtime found` | That Python version is not installed. Run `py -0` and use a listed 3.12–3.14 version, or install one from python.org. |
| `cd $HOME\code` → *path not found* | `$HOME` only works in PowerShell. In CMD use `%USERPROFILE%`. |
| `running scripts is disabled` (PowerShell) | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, then activate again. |
| `No matching distribution found for …` | Usually a typo in the package name, or a Python version outside 3.12–3.14. |
| `ModuleNotFoundError: valentine` | The virtual environment is not active. Run `.venv\Scripts\activate.bat`. |
| `git` is not recognised | Install Git (`winget install -e --id Git.Git`) and reopen the terminal. |
| `Failed to download required NLTK resource(s)` | Run `python -m nltk.downloader punkt_tab omw-1.4 stopwords wordnet` once. |
| `PulpSolverError: ... cbc` (Distribution-based) | Import Valentine through `src/matching.py`, which patches the solver call; install `highspy` for the fallback solver. |

## 🗺️ Roadmap

- [x] Topic and reference paper chosen
- [x] Environment set up (Python, Git, Valentine)
- [x] Data source identified (`dudenzz/lineage` CSV exports)
- [x] Problems in the exports found; data replaced by benchmark v2 (regenerated from the scenario scripts)
- [x] Data loading and ground truth (table-level lineage)
- [x] Exploratory data analysis
- [x] Tool selection and introductory notebook
- [x] Pre-processing and candidate pairs
- [x] Run all Valentine matchers on all table pairs
- [x] Turn column scores into table scores and evaluate (Precision, Recall, PR-AUC, Hits@k)
- [x] Comparison with the GNN baseline paper (first iteration)
- [x] Error analysis: which kinds of lineage are found or missed (by relation and scenario type)
- [x] Combine aggregations and matchers (second iteration)
- [x] Extra experiments: table names on/off, lineage direction
- [x] Draft technical report (Milestone 5)
- [x] Final model without the naming convention (pair features + gradient boosting)
- [x] Predicted links as RDDL triples, SPARQL queries
- [x] Final report and presentation (Milestone 6)

## 📖 References

- J. Dutkiewicz, P. Misiorek, R. Wrembel. **Relational Database Data Lineage Ontology.** arXiv:2605.16068, 2026. · [code & data](https://github.com/dudenzz/lineage)
- J. Dutkiewicz, P. Misiorek, R. Wrembel. **Data Lineage Discovery in Databases Based on Knowledge Graph Link Prediction.** EDBT/ICDT Workshops, CEUR-WS vol. 4192, 2026.
- C. Koutras et al. **Valentine: Evaluating Matching Techniques for Dataset Discovery.** IEEE ICDE 2021. · [documentation](https://delftdata.github.io/valentine/)
- Microsoft. **Northwind sample database.** [sql-server-samples](https://github.com/microsoft/sql-server-samples/tree/master/samples/databases/northwind-pubs)
