"""Load Microsoft's Northwind script (instnwnd.sql) into DuckDB.

Only the 13 tables and their rows are loaded: the script's own views and
stored procedures are not part of the lineage benchmark (the exported CSVs
of the reference paper contain only the 13 tables plus the scenario objects).
"""

import re
from datetime import datetime
from pathlib import Path

import duckdb

TYPE_MAP = {
    "int": "INTEGER", "smallint": "SMALLINT", "tinyint": "TINYINT", "bit": "BOOLEAN",
    "money": "DECIMAL(19,4)", "smallmoney": "DECIMAL(10,4)", "real": "FLOAT", "float": "DOUBLE",
    "datetime": "TIMESTAMP", "smalldatetime": "TIMESTAMP", "image": "BLOB", "ntext": "VARCHAR",
    "text": "VARCHAR", "nvarchar": "VARCHAR", "varchar": "VARCHAR", "nchar": "VARCHAR", "char": "VARCHAR",
}


def _clean_name(name):
    name = name.strip()
    name = re.sub(r'^(\[?dbo\]?|"dbo")\.', "", name, flags=re.I)
    return name.strip('[]"')


def _split_statements(script):
    """Batches separated by GO lines."""
    batch = []
    for line in script.splitlines():
        if line.strip().upper() == "GO":
            yield "\n".join(batch)
            batch = []
        else:
            batch.append(line)
    if batch:
        yield "\n".join(batch)


def _parse_create(block):
    m = re.search(r"CREATE\s+TABLE\s+(.+?)\s*\((.*)\)\s*(ON\s+\[PRIMARY\])?\s*$", block, re.S | re.I)
    name = _clean_name(m.group(1))
    body = m.group(2)
    columns, depth, current = [], 0, ""
    for ch in body:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            columns.append(current)
            current = ""
        else:
            current += ch
    columns.append(current)
    cols = []
    for c in columns:
        c = c.strip()
        if not c or re.match(r"(CONSTRAINT|PRIMARY|FOREIGN|CHECK)\b", c, re.I):
            continue
        cm = re.match(r'("[^"]+"|\[[^\]]+\]|\w+)\s+"?\[?(\w+)\]?"?\s*(?:\(\s*(\d+)\s*\))?', c)
        kind = cm.group(2).lower()
        pad = int(cm.group(3)) if kind in ("nchar", "char") and cm.group(3) else None
        cols.append((cm.group(1).strip('"[]'), TYPE_MAP[kind], pad))
    return name, cols


def _values(text):
    """Tokenise the VALUES(...) list of an INSERT."""
    out, i = [], 0
    while i < len(text):
        ch = text[i]
        if ch in " \t\r\n,":
            i += 1
        elif ch == "'" or (ch in "Nn" and text[i + 1:i + 2] == "'"):
            if ch != "'":
                i += 1
            j, buf = i + 1, []
            while True:
                if text[j] == "'" and text[j + 1:j + 2] == "'":
                    buf.append("'")
                    j += 2
                elif text[j] == "'":
                    break
                else:
                    buf.append(text[j])
                    j += 1
            out.append("".join(buf))
            i = j + 1
        elif text[i:i + 2].lower() == "0x":
            m = re.match(r"0x[0-9A-Fa-f]*", text[i:])
            out.append(bytes.fromhex(m.group(0)[2:]))
            i += len(m.group(0))
        else:
            m = re.match(r"[^,\s]+", text[i:])
            tok = m.group(0)
            out.append(None if tok.upper() == "NULL" else (float(tok) if "." in tok else int(tok)))
            i += len(tok)
    return out


def load(script_path, con=None):
    con = con or duckdb.connect()
    script = Path(script_path).read_text(encoding="utf-8")
    script = re.sub(r"/\*.*?\*/", "", script, flags=re.S)
    script = re.sub(r"--[^\n]*", "", script)
    schema = {}
    rows = {}
    for batch in _split_statements(script):
        for stmt in re.split(r"\n\s*(?=INSERT\s)", batch, flags=re.I):
            s = stmt.strip()
            if re.match(r"CREATE\s+TABLE", s, re.I):
                name, cols = _parse_create(s)
                schema[name] = cols
                rows[name] = []
            elif re.match(r"INSERT\s", s, re.I):
                m = re.match(r'INSERT\s+(?:INTO\s+)?("[^"]+"|\[[^\]]+\]|[\w\.\[\]"]+)\s*(?:\(([^)]*)\))?\s*VALUES\s*\((.*)\)\s*;?\s*$',
                             s, re.S | re.I)
                name = _clean_name(m.group(1))
                names = ([c.strip().strip('"[]') for c in m.group(2).split(",")] if m.group(2)
                         else [c for c, _, _ in schema[name]])
                rows[name].append(dict(zip(names, _values(m.group(3)))))
    for name, cols in schema.items():
        con.execute(f'CREATE TABLE "{name}" (' + ", ".join(f'"{c}" {t}' for c, t, _ in cols) + ")")
        data = []
        for r in rows[name]:
            vals = []
            for c, t, pad in cols:
                v = r.get(c)
                if pad and isinstance(v, str):
                    v = v.rstrip(" ")       # stored without blanks; padded to n again on export
                if t == "TIMESTAMP" and isinstance(v, str):
                    v = datetime.strptime(v, "%m/%d/%Y")          # SET DATEFORMAT mdy
                elif t == "BOOLEAN" and v is not None:
                    v = bool(v)
                vals.append(v)
            data.append(vals)
        if data:
            con.executemany(f'INSERT INTO "{name}" VALUES (' + ",".join("?" * len(cols)) + ")", data)
    return con, schema


def char_columns(script_path):
    """{table: {column: n}} of the CHAR/NCHAR columns of the Northwind tables."""
    script = Path(script_path).read_text(encoding="utf-8")
    script = re.sub(r"/\*.*?\*/", "", script, flags=re.S)
    script = re.sub(r"--[^\n]*", "", script)
    out = {}
    for batch in _split_statements(script):
        s = batch.strip()
        s = re.split(r"\n\s*(?=INSERT\s)", s, flags=re.I)[0].strip()
        if re.match(r"CREATE\s+TABLE", s, re.I):
            name, cols = _parse_create(s)
            out[name.lower()] = {c.lower(): pad for c, _, pad in cols if pad}
    return out


if __name__ == "__main__":
    import sys
    con, schema = load(sys.argv[1])
    for t in schema:
        print(t, con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0])
