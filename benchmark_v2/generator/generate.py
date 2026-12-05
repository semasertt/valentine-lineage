"""Generate a new version of the Northwind lineage benchmark as CSV files.

Every split is one fresh Northwind database (Microsoft's instnwnd.sql, the
same script the benchmark tool uses) in which a set of scenario scripts from
github.com/dudenzz/lineage/src/SQL_scripts is run in order, with one shared
GlobalIDSequence and one DataLineage log, as the tool's "Add scenario" option
does. The database is then exported in the layout of csv/train.

Default design (the nine tasks of the reference paper: selection, join and
union, each with no / linear / non-linear transformations; 20 scenarios
each):

    train : scenarios 1-3   of every task  (27 scenarios)
    test  : scenarios 18-20 of every task  (27 scenarios)
    multi : scenarios 4-6   of every task  (27 scenarios)

Usage:
    python generate.py --scripts <lineage>/src/SQL_scripts --northwind instnwnd.sql --out new_dataset
"""

import argparse
import csv
import os
import re
import shutil
import time

import database
import export
import northwind
import tsql

TASKS = [
    "notrans_sel_tsf", "linear_sel_tsf", "nonlinear_sel_tsf",
    "notrans_join_tsf", "linear_join_tsf", "nonlinear_join_tsf",
    "notrans_uni_tsf", "linear_uni_tsf", "nonlinear_uni_tsf",
]

SPLITS = {
    "train": [1, 2, 3],
    "test": [18, 19, 20],
    "multi": [4, 5, 6],
}

CREATE_RE = re.compile(r"CREATE\s+(?:OR\s+ALTER\s+)?(TABLE|VIEW)\s+([#\w\.\[\]]+)", re.I)


def created_objects(script):
    return [(kind.upper(), tsql.clean_ident(name)) for kind, name in CREATE_RE.findall(script)]


def build_split(name, numbers, scripts_dir, nw_script, out_dir, seed, now):
    con = database.new_database(nw_script, seed=seed)
    it = tsql.Interpreter(con, now=now)
    manifest = []
    owners = {}
    for task in TASKS:
        for n in numbers:
            rel = f"{task}/scenario{n}.sql"
            script = open(os.path.join(scripts_dir, rel), encoding="utf-8").read()
            for kind, obj in created_objects(script):
                if obj.startswith("#"):
                    continue
                if obj.lower() in owners and owners[obj.lower()] != rel:
                    raise SystemExit(f"{name}: {obj} is created by {owners[obj.lower()]} and {rel}; "
                                     "pick scenarios without name clashes")
                owners[obj.lower()] = rel
            before = con.execute("SELECT COUNT(*) FROM DataLineage").fetchone()[0]
            it.run_script(script, rel)
            after = con.execute("SELECT COUNT(*) FROM DataLineage").fetchone()[0]
            for kind, obj in created_objects(script):
                manifest.append({"split": name, "task": task, "scenario": n, "script": rel,
                                 "object": obj, "file": export.parse_name(obj) + ".csv" if not obj.startswith("#")
                                 else "(temporary, not exported)", "object_type": kind.lower(),
                                 "lineage_rows_added_by_script": after - before})
    folder = os.path.join(out_dir, name)
    shutil.rmtree(folder, ignore_errors=True)
    chars = {**northwind.char_columns(nw_script), **it.char_columns}
    written = export.export(con, folder, chars)
    links = con.execute("""SELECT SourceName, TargetName, COUNT(*) FROM DataLineage
                           GROUP BY 1, 2 ORDER BY 2, 1""").fetchall()
    con.close()
    return manifest, written, links


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scripts", required=True, help="src/SQL_scripts of github.com/dudenzz/lineage")
    ap.add_argument("--northwind", required=True, help="instnwnd.sql (Microsoft sql-server-samples)")
    ap.add_argument("--out", default="new_dataset")
    ap.add_argument("--seed", type=float, default=0.42, help="seed for NEWID()/RAND() in the scenarios")
    ap.add_argument("--now", default="2026-11-28 12:00:00", help="value of GETDATE() in the scenarios")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    all_manifest, summary = [], []
    for name, numbers in SPLITS.items():
        t = time.time()
        manifest, written, links = build_split(name, numbers, args.scripts, args.northwind, args.out,
                                               args.seed, args.now)
        all_manifest += manifest
        derived = {o for o in written if o.lower() not in northwind_tables()} - {"DataLineage"}
        summary.append({"split": name, "scenarios": len(numbers) * len(TASKS), "files": len(written),
                        "derived objects exported": len(derived),
                        "empty objects": sum(1 for o, n in written.items() if n == 0),
                        "lineage rows": written["DataLineage"], "table-level links": len(links)})
        print(summary[-1], f"({time.time() - t:.0f} s)", flush=True)
    with open(os.path.join(args.out, "scenarios.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(all_manifest[0]))
        w.writeheader()
        w.writerows(all_manifest)
    with open(os.path.join(args.out, "summary.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0]))
        w.writeheader()
        w.writerows(summary)


def northwind_tables():
    return {"categories", "customercustomerdemo", "customerdemographics", "customers", "employees",
            "employeeterritories", "order details", "orders", "products", "region", "shippers",
            "suppliers", "territories"}


if __name__ == "__main__":
    main()
