"""Check the emulator against the original SQL Server exports.

The original csv/train of github.com/dudenzz/lineage was produced on SQL
Server from join scenarios 1, 2, 4 and 5, and csv/test from join scenario 3.
This script runs the same scenarios with the emulator and compares every
table with the original export:

* text is compared without non-ASCII characters, because the original exports
  wrote accented letters in a broken encoding (Tourtiere vs Tourtière);
* tables with a generated ID are also compared without that first column,
  because the original run stopped some cursors early (63 rows), which
  shifts every later GlobalIDSequence value;
* the table-level lineage links of both are compared.

Usage (from the repository root):
    python benchmark_v2/generator/validate_against_original.py --lineage lineage --northwind instnwnd.sql
"""

import argparse
import os
import re
import sys
import tempfile
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "src"))           # the project's lineage_data.py

import database  # noqa: E402
import export  # noqa: E402
import northwind  # noqa: E402
import tsql  # noqa: E402
from lineage_data import clean_value, norm, read_csv  # noqa: E402

ORIGINAL = {
    "train": ["join/scenario1.sql", "join/scenario2.sql", "join/scenario4.sql", "join/scenario5.sql"],
    "test": ["join/scenario3.sql"],
}


def fold(x):
    """Drop non-ASCII characters (matches the broken encoding of csv/test)."""
    return re.sub(r"[^\x20-\x7e]", "", str(x)).rstrip()


def fold_accents(x):
    """Remove accents (matches the transliteration of csv/train: Tourtière -> Tourtiere)."""
    return unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode().rstrip()


def load(folder):
    tables = {}
    for f in os.listdir(folder):
        df = read_csv(os.path.join(folder, f))
        for c in df.columns:
            df[c] = df[c].map(lambda v: clean_value(v)[0] if isinstance(v, str) else v)
        tables[norm(f)] = df
    return tables


def row_keys(df, skip_first=False):
    cols = list(df.columns[1:] if skip_first else df.columns)
    cols = [c for c in cols if c.lower() not in ("photo", "picture", "notes")]
    values = df[cols].fillna("<NULL>").astype(str)
    return [tuple("|".join(f(x) for x in r) for f in (fold, fold_accents)) for r in values.itertuples(index=False)]


def reproduced(a, b, skip_first=False):
    """Original rows of a found in b under either folding."""
    new = row_keys(b, skip_first)
    seen = [{k[i] for k in new} for i in range(2)]
    return sum(1 for k in set(row_keys(a, skip_first)) if k[0] in seen[0] or k[1] in seen[1]), len(set(row_keys(a, skip_first)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lineage", required=True, help="clone of github.com/dudenzz/lineage")
    ap.add_argument("--northwind", required=True, help="instnwnd.sql")
    args = ap.parse_args()
    chars = northwind.char_columns(args.northwind)
    for split, scripts in ORIGINAL.items():
        con = database.new_database(args.northwind)
        it = tsql.Interpreter(con)
        for s in scripts:
            it.run_script(open(os.path.join(args.lineage, "src", "SQL_scripts", s), encoding="utf-8").read(), s)
        out = tempfile.mkdtemp(prefix=f"recreated_{split}_")
        export.export(con, out, {**chars, **it.char_columns})
        old, new = load(os.path.join(args.lineage, "csv", split)), load(out)
        print(f"===== csv/{split}  ({', '.join(scripts)})")
        print(f"{'object':28s} {'rows orig':>9s} {'rows new':>9s}  original rows reproduced")
        for name in sorted(set(old) & set(new)):
            if name == "datalineage":
                continue
            a, b = old[name], new[name]
            found, total = reproduced(a, b)
            note = ""
            if found < total and len(a.columns) > 1:
                found2, total2 = reproduced(a, b, True)
                if found2 > found:
                    found, total, note = found2, total2, " (without the generated ID column)"
            if name == "employees":
                note = " (original export split rows at line breaks in Notes)"
            print(f"{name:28s} {len(a):9d} {len(b):9d}  {found}/{total}{note}")
        lo, ln = old["datalineage"], new["datalineage"]
        po = set(zip(lo.iloc[:, 0].map(norm), lo.iloc[:, 3].map(norm)))
        pn = set(zip(ln.iloc[:, 0].map(norm), ln.iloc[:, 3].map(norm)))
        print(f"table-level lineage links: original {len(po)}, new {len(pn)}, "
              f"common {len(po & pn)}, only original {sorted(po - pn)}, only new {sorted(pn - po)}\n")


if __name__ == "__main__":
    main()
