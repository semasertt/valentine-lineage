# Benchmark v2: Northwind lineage scenarios, regenerated

A new version of the Northwind lineage benchmark, generated on **28.11.2026** for Milestone 5 after the feedback
to change the dataset. It replaces the three CSV exports we used so far (`lineage/csv/train`, `lineage/csv/test`,
`lineage/results_csv/multi_scenario`, 30 evaluable links) with three new splits built from the scenario scripts
of the reference paper (205 evaluable links, including union scenarios, which the old exports did not have).

| split | scenarios | objects (files) | objects with rows | logged table links | evaluable links | of which bridged | candidate pairs | share of links |
|---|---|---|---|---|---|---|---|---|
| train | 27 | 58 | 56 | 77 | 68 | 9 | 3,080 | 2.2 % |
| test | 27 | 58 | 54 | 81 | 73 | 8 | 2,862 | 2.6 % |
| multi | 27 | 58 | 52 | 71 | 64 | 7 | 2,652 | 2.4 % |
| **all** | **81** | | | **229** | **205** | **24** | **8,594** | 2.4 % |
| *old data* | | | | | *30* | *3* | *842* | *3.6 %* |

"Evaluable links" and "candidate pairs" are counted with our own pipeline (`src/eda.py`, `src/preprocessing.py`):
links between two objects that have rows, links over a temporary table without data bridged.

## How the data is built

* **Database:** Microsoft's Northwind script
  [`instnwnd.sql`](https://github.com/microsoft/sql-server-samples/tree/master/samples/databases/northwind-pubs).
  It is the same script the benchmark tool of the paper uses (`src/benchmark_tool/config.py`,
  `db_script.sql` is a copy of it).
* **Scenarios:** the scripts of the paper's nine tasks in
  [`src/SQL_scripts`](https://github.com/dudenzz/lineage/tree/main/src/SQL_scripts): selection, join and union,
  each with no, linear and non-linear transformations (`notrans_sel_tsf` … `nonlinear_uni_tsf`), 20 scenarios
  per task.
* **One split = one database.** A fresh Northwind is created, the lineage structure of the tool is added
  (`DataLineage` table, `GlobalIDSequence`), then the split's scenarios run one after the other, as the tool's
  "Add scenario" option does. Finally all tables and views are exported. Temporary tables (`##Temp…`) live in
  tempdb and are not exported, as in the tool's exports `csv/train` and `csv/test`; links through them are logged
  and become bridged links.

| split | scenarios of every task | role in our protocol |
|---|---|---|
| `train` | 1, 2, 3 | choose matcher, aggregation, threshold, stacking weights |
| `test` | 18, 19, 20 | held-out |
| `multi` | 4, 5, 6 | held-out |

Links per task:

| task | train | test | multi |
|---|---|---|---|
| notrans_sel_tsf | 9 | 9 | 9 |
| linear_sel_tsf | 9 | 9 | 7 |
| nonlinear_sel_tsf | 9 | 7 | 7 |
| notrans_join_tsf | 6 | 8 | 7 |
| linear_join_tsf | 6 | 9 | 6 |
| nonlinear_join_tsf | 9 | 12 | 9 |
| notrans_uni_tsf | 8 | 7 | 7 |
| linear_uni_tsf | 6 | 6 | 6 |
| nonlinear_uni_tsf | 6 | 6 | 6 |

`scenarios.csv` lists every object with its split, task, scenario number, script and file, so results can be
reported per task like in the paper (true labels, no need to guess the scenario type from the data).
`summary.csv` has the first table.

Six objects are empty because the scenario's filter selects no rows in Northwind (checked by hand, e.g.
`nonlinear_sel_tsf/scenario18` keeps condiments with `UnitPrice² / 1000 > 50`, but the most expensive condiment
costs 43.90). SQL Server gives the same empty tables; our pipeline skips objects without rows.

## File format

Same layout as `lineage/csv/train`, so `src/lineage_data.py` reads it unchanged: one file per table or view,
named like the tool does (`vw_IntlProductPricing` → `vwIntlProductPricing.csv`), `;` separated, `\r` line ends,
a second row with Python types, nulls as `None`, row-level log in `DataLineage.csv`. Two differences, both
fixes: text is clean UTF-8 (the originals wrote accented text as byte literals such as
`b'Toms Spezialit\xe4ten'` or in a broken encoding), and line breaks inside a value are replaced by a space (in
the originals they split rows of `Employees`).

## No SQL Server: an emulator, checked against the original exports

SQL Server was not available, so `generator/tsql.py` runs the T-SQL of the scenarios itself: GO batches,
variables, cursors with `FETCH`/`WHILE`, `IF`/`ELSE`, sequences, views, global temporary tables and stored
procedures in Python, and every SQL statement in DuckDB after translating it with sqlglot. All 180 scripts of the
nine tasks run without error.

To check it, `generator/validate_against_original.py` re-creates the paper's own exports (`csv/train` = join
scenarios 1, 2, 4, 5; `csv/test` = join scenario 3, both produced on SQL Server) and compares them row by row:

| original export | result |
|---|---|
| 13 Northwind tables | every row reproduced, except 1 of 91 `Customers` rows (broken encoding in the original) and `Employees` (the original split rows at line breaks) |
| views (`vwOrderFulfillment`, `vwOrderEmployeeContext`, `vwEmployeeHierarchy`, `vwProductSupplierMatch`, `vwProductFullCatalog`) | every row reproduced |
| derived tables | every original row reproduced; the original run stopped some cursors after 63 rows (e.g. `TableFulfillmentLeads` 63 of 830 rows), which also shifts the later sequence values, so 6 tables match without their generated ID column |
| table-level lineage links | `csv/test` identical (6/6); `csv/train` all 13 original links reproduced, plus 3 links of the view of join scenario 4 that the original log does not have, although the script writes them |

Known differences to SQL Server, none of which changes which tables are linked:

* `CHECKSUM(x)` (used as a pseudo-random number in 4 non-linear scripts) has no documented algorithm; a
  deterministic 32-bit hash stands in for it, so those computed values differ from a SQL Server run.
* `NEWID()` (randomness) uses a seeded generator and `GETDATE()` is fixed to 2026-11-28 12:00:00 (`--seed`,
  `--now`), so every run gives byte-identical files.
* Integer division and `+` on strings are recognised from the column and variable types; a few expressions whose
  type cannot be inferred would keep DuckDB's behaviour (none failed in the 180 scripts).

## Regenerate or validate

```
pip install duckdb sqlglot
# from the repository root, with lineage/ cloned and instnwnd.sql downloaded:
python benchmark_v2/generator/generate.py --scripts lineage/src/SQL_scripts --northwind instnwnd.sql --out benchmark_v2
python benchmark_v2/generator/validate_against_original.py --lineage lineage --northwind instnwnd.sql
```

Generation takes about one minute. The split design is the `SPLITS` dictionary at the top of `generate.py`; the
script refuses two scenarios in one split that create an object with the same name.

## Use it in the pipeline

1. In `src/lineage_data.py`, point the loader at the new folders:

   ```python
   LINEAGE_DIR = Path(__file__).resolve().parent.parent / "benchmark_v2"
   SPLITS = {"train": "train", "test": "test", "multi": "multi"}
   ```

2. **Delete the old caches**, they do not know which data they belong to: `data/processed/` and
   `results/column_scores_*.csv.gz`, `results/timings_*.csv`.
3. Run `03_preprocessing` → `04_experiments` → `05_second_iteration`. Matching is about 10 times more work than
   before: about **50 minutes** for all six matchers with raw names on a laptop (Cupid alone about 25 minutes),
   once; later runs read the cache.
