"""Write a database in the layout of the benchmark's csv/train exports.

Layout (as in github.com/dudenzz/lineage/csv/train, produced with pyodbc from
SQL Server): one file per table and per view, named with
``helpers.parse_name`` (no ``_``, ``#`` or spaces); ``;`` separated; ``\\r``
line ends; a second row with the Python type of each column
(``<class 'int'>``); nulls written as ``None``; ``;`` inside a value replaced
by ``,``; and the row-level log in ``DataLineage.csv``.

Differences to the original exports, on purpose:
* text is written as UTF-8 (the originals wrote non-ASCII text as Python byte
  literals such as ``b'Toms Spezialit\\xe4ten'``);
* line breaks inside a value are replaced by a space (in the originals they
  split a row in two, e.g. in Employees.Notes);
* temporary tables (``#t``, ``##t``) are not exported, as in the originals:
  they live in tempdb, outside the database the tool exports.
"""

import os
from datetime import date, datetime
from decimal import Decimal

PY_TYPES = {
    "INTEGER": "int", "BIGINT": "int", "SMALLINT": "int", "TINYINT": "int", "HUGEINT": "int",
    "BOOLEAN": "bool", "DOUBLE": "float", "FLOAT": "float", "DATE": "str", "TIMESTAMP": "str",
    "BLOB": "bytes", "UUID": "str",
}


def parse_name(name):
    """helpers.parse_name of the benchmark tool."""
    return name.replace("#", "").replace("_", "").replace(" ", "").strip("[").strip("]")


def py_type(duck_type):
    t = duck_type.upper()
    if t.startswith("DECIMAL"):
        return "<class 'decimal.Decimal'>"
    if t.startswith("VARCHAR"):
        return "<class 'str'>"
    return f"<class '{PY_TYPES.get(t, 'str')}'>"


def cell(v, pad=None):
    if v is None:
        return "None"
    if isinstance(v, datetime):
        s = v.strftime("%Y-%m-%d %H:%M:%S")
    elif isinstance(v, date):
        s = v.isoformat()
    elif isinstance(v, bool):
        s = str(v)
    elif isinstance(v, Decimal):
        s = str(v)
    elif isinstance(v, (bytes, bytearray)):
        s = str(bytes(v))
    elif isinstance(v, float):
        s = repr(v)
    else:
        s = str(v)
        if pad:
            s = s.ljust(pad)
    return s.replace(";", ",").replace("\r\n", " ").replace("\r", " ").replace("\n", " ")


def write_table(con, name, path, pads=None):
    pads = pads or {}
    cols = con.execute(
        "SELECT column_name, data_type FROM information_schema.columns WHERE table_name = ? ORDER BY ordinal_position",
        [name]).fetchall()
    rows = con.execute(f'SELECT * FROM "{name}"').fetchall()
    lines = [";".join(c for c, _ in cols), ";".join(py_type(t) for _, t in cols)]
    for r in rows:
        lines.append(";".join(cell(v, pads.get(c.lower())) for v, (c, _) in zip(r, cols)))
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write("\r".join(lines) + "\r")
    return len(rows)


def export(con, folder, char_columns):
    """char_columns: {table name lower: {column lower: n}} for CHAR/NCHAR columns."""
    os.makedirs(folder, exist_ok=True)
    objects = con.execute(
        "SELECT table_name, table_type FROM information_schema.tables ORDER BY table_name").fetchall()
    written = {}
    for name, kind in objects:
        if name.startswith(("ltmp__", "gtmp__")):
            continue
        file = "DataLineage.csv" if name == "DataLineage" else parse_name(name) + ".csv"
        written[name] = write_table(con, name, os.path.join(folder, file), char_columns.get(name.lower()))
    return written
