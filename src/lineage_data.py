"""Load the Northwind lineage benchmark (github.com/dudenzz/lineage).

The benchmark comes in two CSV layouts:

* ``csv/train`` and ``csv/test``: ``;`` separated, ``\\r`` line endings, a
  second row with Python type names, nulls written as ``None`` and a
  ``DataLineage.csv`` log.
* ``results_csv/multi_scenario``: ``;`` separated, ``\\n`` line endings, no
  type row, nulls written as ``NULL`` and a ``lineage.csv`` log.

``load_split`` hides these differences and returns every table as a
DataFrame of strings plus the table-level lineage links.
"""

import ast
import io
import re
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

LINEAGE_DIR = Path(__file__).resolve().parent.parent / "lineage"

SPLITS = {
    "train": "csv/train",
    "test": "csv/test",
    "multi": "results_csv/multi_scenario",
}

NORTHWIND_TABLES = {
    "categories", "customercustomerdemo", "customerdemographics", "customers",
    "employees", "employeeterritories", "orderdetails", "orders", "products",
    "region", "shippers", "suppliers", "territories",
}

# Lineage that the scenario scripts write to the log but that is missing from
# the exported log CSV. Recovered from the benchmark's own SQL, so the ground
# truth stays the benchmark's: without them, pairs that are true links are
# counted as negatives.
RECOVERED_LINKS = {
    "train": [
        # lineage/src/SQL_scripts/join/scenario4.sql, sections 1 and 2
        ("Products", "vw_ProductSupplierMatch"),
        ("Suppliers", "vw_ProductSupplierMatch"),
        ("vw_ProductSupplierMatch", "Table_SupplyChainStaging"),
    ],
}

LOG_FILES = ("DataLineage.csv", "lineage.csv")
SKIPPED_FILES = ("lineageMetadata.csv",)
NULL_MARKERS = ("None", "NULL", "")


def norm(name):
    """Match file names and lineage-log names: vw_OrderFulfillment,
    vwOrderFulfillment.csv, [Order Details] and ##TempAtRisk all become
    lower-case letters and digits only."""
    name = re.sub(r"\.csv$", "", name)
    return re.sub(r"[^0-9a-z]", "", name.lower())


def clean_value(value):
    """Turn byte-string literals such as b'Toms Spezialit\\xe4ten' back
    into text. Returns (value, was_byte_string)."""
    if isinstance(value, str) and len(value) > 3 and value[0] == "b" and value[1] in "'\"" and value[-1] == value[1]:
        try:
            return ast.literal_eval(value).decode("latin-1"), True
        except (ValueError, SyntaxError):
            pass
    return value, False


def read_csv(path):
    """Read one benchmark CSV as strings, whatever its layout."""
    text = Path(path).read_text(encoding="utf-8")
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if len(lines) > 1 and lines[1].startswith("<class"):
        del lines[1]
    df = pd.read_csv(io.StringIO("\n".join(lines)), sep=";", dtype=str,
                     keep_default_na=False)
    return df.replace(list(NULL_MARKERS), pd.NA)


@dataclass
class Split:
    name: str
    tables: dict = field(default_factory=dict)        # norm name -> DataFrame
    display: dict = field(default_factory=dict)       # norm name -> name as in the log or file
    lineage_rows: pd.DataFrame = None                 # row-level log, columns source/target/...
    links: set = field(default_factory=set)           # {(source, target)} by norm name
    recovered: set = field(default_factory=set)       # links of RECOVERED_LINKS (subset of links)
    byte_strings: int = 0                             # values repaired by clean_value
    log_values_repaired: int = 0                      # empty TargetIDs filled by repair_log_targets

    @property
    def objects(self):
        """Every object named in a file or in the lineage log."""
        names = set(self.tables)
        for s, t in self.links:
            names.update((s, t))
        return sorted(names)

    def kind(self, name):
        """original Northwind table, a derived object type, or a derived
        object left over from another scenario whose lineage is not logged."""
        if name in NORTHWIND_TABLES:
            return "original"
        if name not in {t for _, t in self.links}:
            return "unlogged"
        for prefix, kind in (("vw", "view"), ("temp", "temporary"), ("final", "final")):
            if name.startswith(prefix):
                return kind
        return "derived table"


def load_split(split):
    folder = LINEAGE_DIR / SPLITS[split]
    result = Split(split)

    for path in sorted(folder.glob("*.csv")):
        if path.name in LOG_FILES or path.name in SKIPPED_FILES:
            continue
        df = read_csv(path)
        repaired = 0
        for col in df.columns:
            cleaned = df[col].map(lambda v: clean_value(v) if isinstance(v, str) else (v, False))
            repaired += int(sum(flag for _, flag in cleaned))
            df[col] = [v for v, _ in cleaned]
        result.byte_strings += repaired
        result.tables[norm(path.name)] = df
        result.display[norm(path.name)] = path.stem

    log_path = next(folder / f for f in LOG_FILES if (folder / f).exists())
    log = read_csv(log_path)
    log.columns = ["source", "source_key", "source_value", "target", "target_key", "target_value"]
    for col in ("source_value", "target_value"):
        cleaned = log[col].map(lambda v: clean_value(v) if isinstance(v, str) else (v, False))
        result.byte_strings += int(sum(flag for _, flag in cleaned))
        log[col] = [v for v, _ in cleaned]
    log, result.log_values_repaired = repair_log_targets(log, result.tables)
    result.lineage_rows = log

    for source, target in log[["source", "target"]].drop_duplicates().itertuples(index=False):
        result.links.add((norm(source), norm(target)))
        result.display.setdefault(norm(source), source)
        result.display.setdefault(norm(target), target)

    for source, target in RECOVERED_LINKS.get(split, []):
        link = (norm(source), norm(target))
        if link not in result.links:
            result.links.add(link)
            result.recovered.add(link)
        result.display.setdefault(norm(source), source)
        result.display.setdefault(norm(target), target)

    return result


def repair_log_targets(log, tables):
    """Fill empty TargetIDs of the row-level log.

    In ``multi`` the log of ``OrderDetailsDummy -> OrderSummary`` has an empty
    TargetID in 829 of 830 rows. The target key (``OrderID``) is also a column
    of the source table, so the missing value is the source row's ``OrderID``,
    found through the logged source key. Returns (log, number of values filled)."""
    log = log.copy()
    filled = 0
    for (source, source_key, target_key), group in log[log.target_value.isna()].groupby(
            ["source", "source_key", "target_key"]):
        table = tables.get(norm(source))
        if table is None or source_key not in table or target_key not in table:
            continue
        lookup = table.drop_duplicates(source_key).set_index(source_key)[target_key]
        values = group.source_value.map(lookup)
        log.loc[values.index, "target_value"] = values
        filled += int(values.notna().sum())
    return log, filled


def load_all():
    return {split: load_split(split) for split in SPLITS}
