"""A small T-SQL interpreter on top of DuckDB.

The lineage scenarios of the benchmark (github.com/dudenzz/lineage,
src/SQL_scripts) are procedural T-SQL written for SQL Server: GO batches,
variables, cursors with FETCH/WHILE loops, IF/ELSE, sequences, views,
global temporary tables and stored procedures without parameters. SQL Server
is not available here, so this module runs the control flow in Python and
every SQL statement or expression in DuckDB, after translating it with
sqlglot (T-SQL -> DuckDB) and fixing what sqlglot cannot know without types:

* ``a + b`` on strings is concatenation in T-SQL  -> ``a || b``
* ``a / b`` on integers is integer division        -> ``a // b``
* FLOAT is 8 bytes, MONEY/BIT have no DuckDB type   -> DOUBLE, DECIMAL(19,4), BOOLEAN
* ``#t`` / ``##t`` temporary tables                 -> tables ``ltmp__t`` / ``gtmp__t``
* ``OBJECT_ID('x')``                                -> looked up in the DuckDB catalog
* ``NEXT VALUE FOR s``                              -> DuckDB sequence ``nextval('s')``

Values assigned to variables are converted to the declared T-SQL type
(INT truncates, DECIMAL(p,s) rounds half away from zero, NVARCHAR(n) cuts).
"""

import re
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal

import duckdb
import sqlglot
from sqlglot import exp

STARTERS = {
    "DECLARE", "SET", "IF", "ELSE", "WHILE", "BEGIN", "END", "OPEN", "FETCH", "CLOSE", "DEALLOCATE",
    "EXEC", "EXECUTE", "PRINT", "RETURN", "BREAK", "CONTINUE", "INSERT", "UPDATE", "DELETE", "DROP",
    "CREATE", "TRUNCATE", "SELECT", "WITH", "ALTER", "MERGE", "RAISERROR", "THROW",
}
TEXT_FUNCS = (exp.Upper, exp.Lower, exp.Substring, exp.Left, exp.Right, exp.Trim, exp.Concat, exp.DPipe,
              exp.Initcap) if hasattr(exp, "Initcap") else (exp.Upper, exp.Lower, exp.Substring, exp.Left,
                                                             exp.Right, exp.Trim, exp.Concat, exp.DPipe)
TEXT_FUNC_NAMES = {"REPLACE", "LTRIM", "RTRIM", "TRIM", "STR", "FORMAT", "REVERSE", "REPLICATE", "STUFF",
                   "CHAR", "NCHAR", "SPACE", "QUOTENAME", "CONCAT", "UPPER", "LOWER", "LEFT", "RIGHT",
                   "SUBSTRING", "STRFTIME", "DATENAME", "CONCAT_WS", "LPAD", "RPAD", "REPEAT"}


class TSQLError(Exception):
    pass


# --- tokens ------------------------------------------------------------------

TOKEN_RE = re.compile(r"""
    (?P<ws>\s+)
  | (?P<comment>--[^\n]*|/\*.*?\*/)
  | (?P<string>N?'(?:[^']|'')*')
  | (?P<ident>\[[^\]]*\]|"[^"]*")
  | (?P<var>@@?\w+)
  | (?P<temp>\#\#?\w+)
  | (?P<word>[A-Za-z_][\w$]*)
  | (?P<num>\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+)
  | (?P<op><>|!=|>=|<=|\|\||[-+*/%=<>(),;.~&|^])
""", re.S | re.X)


class Tok:
    __slots__ = ("kind", "text", "start", "end")

    def __init__(self, kind, text, start, end):
        self.kind, self.text, self.start, self.end = kind, text, start, end

    @property
    def up(self):
        return self.text.upper() if self.kind == "word" else self.text

    def __repr__(self):
        return f"Tok({self.kind},{self.text!r})"


def tokenize(src):
    toks, pos = [], 0
    while pos < len(src):
        m = TOKEN_RE.match(src, pos)
        if not m:
            raise TSQLError(f"cannot tokenize near: {src[pos:pos + 40]!r}")
        kind = m.lastgroup
        if kind not in ("ws", "comment"):
            toks.append(Tok(kind, m.group(), m.start(), m.end()))
        pos = m.end()
    return toks


def split_batches(script):
    batch = []
    for line in script.splitlines():
        if line.strip().upper() in ("GO", "GO;"):
            yield "\n".join(batch)
            batch = []
        else:
            batch.append(line)
    if "\n".join(batch).strip():
        yield "\n".join(batch)


# --- parser --------------------------------------------------------------------

class Node(dict):
    """A statement: Node(kind=..., ...)."""

    def __getattr__(self, k):
        return self[k]


class Parser:
    def __init__(self, src):
        self.src = src
        self.toks = tokenize(src)
        self.i = 0

    def peek(self, k=0):
        j = self.i + k
        return self.toks[j] if j < len(self.toks) else None

    def up(self, k=0):
        t = self.peek(k)
        return t.up if t else None

    def text(self, a, b):
        """Source text of tokens a .. b-1."""
        if a >= b:
            return ""
        return self.src[self.toks[a].start:self.toks[b - 1].end]

    def expect(self, word):
        if self.up() != word:
            raise TSQLError(f"expected {word}, got {self.peek()}")
        self.i += 1

    # end of an expression / generic statement
    def scan_end(self, kind=None, stop_words=STARTERS, allow_first=()):
        """Index of the first token after the statement or expression that
        starts at self.i (not consumed). Stops at ';' or a statement keyword
        at depth 0 outside CASE ... END."""
        depth = case = 0
        j = self.i
        seen_body = False          # INSERT: VALUES/SELECT reached; UPDATE: SET reached
        while j < len(self.toks):
            t = self.toks[j]
            u = t.up
            if t.text == "(":
                depth += 1
            elif t.text == ")":
                depth -= 1
                if depth < 0:
                    return j
            elif depth == 0:
                if t.text == ";":
                    return j
                if u == "CASE":
                    case += 1
                elif u == "END" and case:
                    case -= 1
                elif case == 0 and t.kind == "word" and u in stop_words and j > self.i:
                    prev = self.toks[j - 1].up
                    cont = False
                    if u == "SELECT" and (prev in ("UNION", "ALL", "EXCEPT", "INTERSECT", "(")
                                          or (kind in ("INSERT", "WITH", "CURSOR") and not seen_body)):
                        cont = True
                    elif u == "SET" and kind in ("UPDATE", "MERGE") and not seen_body:
                        cont = True
                    elif kind == "MERGE" and u in ("INSERT", "UPDATE", "DELETE") and prev == "THEN":
                        cont = True
                    elif u in allow_first:
                        cont = True
                    if not cont:
                        return j
                    if u in ("SELECT", "SET"):
                        seen_body = True
                if kind == "INSERT" and u == "VALUES":
                    seen_body = True
            j += 1
        return j

    def skip_semis(self):
        while self.peek() is not None and self.peek().text == ";":
            self.i += 1

    def parse_block(self, until_end=False):
        stmts = []
        while True:
            self.skip_semis()
            t = self.peek()
            if t is None:
                if until_end:
                    raise TSQLError("missing END")
                return stmts
            if until_end and t.up == "END":
                self.i += 1
                return stmts
            stmts.append(self.parse_statement())

    def parse_statement(self):
        self.skip_semis()
        t = self.peek()
        u = t.up
        start = self.i

        if u == "BEGIN":
            nxt = self.up(1)
            if nxt in ("TRAN", "TRANSACTION"):
                self.i += 2
                return Node(kind="noop")
            if nxt == "TRY":
                self.i += 2
                body = []
                while self.up() != "END":
                    body.append(self.parse_statement())
                    self.skip_semis()
                self.i += 1
                self.expect("TRY")
                self.skip_semis()
                handler = []
                if self.up() == "BEGIN" and self.up(1) == "CATCH":
                    self.i += 2
                    while self.up() != "END":
                        handler.append(self.parse_statement())
                        self.skip_semis()
                    self.i += 1
                    self.expect("CATCH")
                return Node(kind="try", body=body, handler=handler)
            self.i += 1
            return Node(kind="block", body=self.parse_block(until_end=True))

        if u in ("COMMIT", "ROLLBACK"):
            self.i += 1
            if self.up() in ("TRAN", "TRANSACTION"):
                self.i += 1
            return Node(kind="noop")

        if u == "IF":
            self.i += 1
            end = self.scan_end()
            cond = self.text(self.i, end)
            self.i = end
            then = self.parse_statement()
            self.skip_semis()
            other = None
            if self.up() == "ELSE":
                self.i += 1
                other = self.parse_statement()
            return Node(kind="if", cond=cond, then=then, other=other)

        if u == "WHILE":
            self.i += 1
            end = self.scan_end()
            cond = self.text(self.i, end)
            self.i = end
            return Node(kind="while", cond=cond, body=self.parse_statement())

        if u == "DECLARE":
            self.i += 1
            if self.peek().kind != "var":
                # DECLARE name CURSOR [options] FOR select
                name = self.peek().text
                self.i += 1
                self.expect("CURSOR")
                while self.up() != "FOR":
                    self.i += 1
                self.i += 1
                end = self.scan_end(kind="CURSOR")
                q = self.text(self.i, end)
                self.i = end
                return Node(kind="cursor", name=name.lower(), query=q)
            decls = []
            while True:
                var = self.peek().text.lower()
                self.i += 1
                if self.up() == "AS":
                    self.i += 1
                # type: word [ ( n [, m] ) ]
                ta = self.i
                self.i += 1
                if self.peek() is not None and self.peek().text == "(":
                    while self.peek().text != ")":
                        self.i += 1
                    self.i += 1
                typ = self.text(ta, self.i)
                init = None
                if self.peek() is not None and self.peek().text == "=":
                    self.i += 1
                    end = self.scan_end(stop_words=STARTERS)
                    # the initialiser ends at a top-level comma
                    j, depth = self.i, 0
                    while j < end:
                        if self.toks[j].text == "(":
                            depth += 1
                        elif self.toks[j].text == ")":
                            depth -= 1
                        elif self.toks[j].text == "," and depth == 0:
                            break
                        j += 1
                    init = self.text(self.i, j)
                    self.i = j
                decls.append((var, typ, init))
                if self.peek() is not None and self.peek().text == ",":
                    self.i += 1
                    continue
                break
            return Node(kind="declare", decls=decls)

        if u == "SET":
            self.i += 1
            if self.peek().kind == "var":
                var = self.peek().text.lower()
                self.i += 1
                op = self.peek().text
                self.i += 1
                if op in ("+", "-", "*", "/") and self.peek().text == "=":
                    self.i += 1
                elif op != "=":
                    raise TSQLError(f"unsupported SET {var} {op}")
                end = self.scan_end()
                e = self.text(self.i, end)
                self.i = end
                if op != "=":
                    e = f"{var} {op} ({e})"
                return Node(kind="assign", targets=[var], exprs=[e], tail="")
            end = self.scan_end()
            self.i = end
            return Node(kind="noop")                    # SET NOCOUNT ON, SET XACT_ABORT ...

        if u == "SELECT" and self.peek(1) is not None and self.peek(1).kind == "var" \
                and self.peek(2) is not None and self.peek(2).text == "=":
            # SELECT @a = expr, @b = expr [FROM ...]
            self.i += 1
            targets, exprs = [], []
            while True:
                targets.append(self.peek().text.lower())
                self.i += 2
                j, depth, case = self.i, 0, 0
                while j < len(self.toks):
                    tt = self.toks[j]
                    if tt.text == "(":
                        depth += 1
                    elif tt.text == ")":
                        depth -= 1
                    elif depth == 0:
                        if tt.up == "CASE":
                            case += 1
                        elif tt.up == "END" and case:
                            case -= 1
                        elif case == 0 and (tt.text in (",", ";") or (tt.kind == "word" and tt.up in
                                {"FROM", "WHERE", "ORDER", "GROUP"} | STARTERS)):
                            break
                    j += 1
                exprs.append(self.text(self.i, j))
                self.i = j
                if self.peek() is not None and self.peek().text == ",":
                    self.i += 1
                    continue
                break
            tail = ""
            if self.up() in ("FROM", "WHERE", "ORDER", "GROUP"):
                a = self.i
                end = self.scan_end(kind="SELECT")
                tail = self.text(a, end)
                self.i = end
            return Node(kind="assign", targets=targets, exprs=exprs, tail=tail)

        if u == "OPEN":
            self.i += 2
            return Node(kind="open", name=self.toks[self.i - 1].text.lower())
        if u in ("CLOSE", "DEALLOCATE"):
            self.i += 2
            return Node(kind="noop" if u == "CLOSE" else "dealloc", name=self.toks[self.i - 1].text.lower())
        if u == "FETCH":
            self.i += 1
            while self.up() != "FROM":
                self.i += 1
            self.i += 1
            name = self.peek().text.lower()
            self.i += 1
            targets = []
            if self.up() == "INTO":
                self.i += 1
                while True:
                    targets.append(self.peek().text.lower())
                    self.i += 1
                    if self.peek() is not None and self.peek().text == ",":
                        self.i += 1
                        continue
                    break
            return Node(kind="fetch", name=name, targets=targets)
        if u in ("PRINT", "RAISERROR", "THROW"):
            self.i += 1
            self.i = self.scan_end()
            return Node(kind="noop")
        if u in ("BREAK", "CONTINUE", "RETURN"):
            self.i += 1
            if u == "RETURN":
                self.i = self.scan_end()
            return Node(kind=u.lower())
        if u in ("EXEC", "EXECUTE"):
            self.i += 1
            name = self.peek().text
            self.i += 1
            end = self.scan_end()
            self.i = end
            return Node(kind="exec", name=clean_ident(name).lower())

        if u == "CREATE" or (u == "ALTER" and self.up(1) in ("PROCEDURE", "PROC", "VIEW")):
            j = self.i + 1
            if self.up(1) == "OR":
                j += 2
            what = self.toks[j].up
            if what in ("PROCEDURE", "PROC"):
                name = clean_ident(self.toks[j + 1].text).lower()
                k = j + 2
                while self.toks[k].up != "AS":
                    k += 1
                body_src = self.src[self.toks[k + 1].start:] if k + 1 < len(self.toks) else ""
                self.i = len(self.toks)
                return Node(kind="proc", name=name, body=body_src)
            if what == "VIEW":
                sql = self.src[self.toks[self.i].start:]
                self.i = len(self.toks)
                return Node(kind="sql", sql=sql)
            end = self.scan_end(kind="CREATE")
            sql = self.text(start, end)
            self.i = end
            return Node(kind="sql", sql=sql)

        # generic SQL statement
        kind = u if u in ("INSERT", "WITH", "UPDATE", "MERGE") else "SQL"
        self.i += 1
        end = self.scan_end(kind=kind)
        sql = self.text(start, end)
        self.i = end
        return Node(kind="sql", sql=sql)


def clean_ident(name):
    name = name.strip()
    name = re.sub(r"^(\[?dbo\]?|\"dbo\")\.", "", name, flags=re.I)
    return name.strip('[]"')


# --- values ----------------------------------------------------------------------

def parse_type(typ):
    m = re.match(r"\s*\[?(\w+)\]?\s*(?:\(\s*(\w+)\s*(?:,\s*(\d+))?\s*\))?", typ or "")
    if not m:
        return ("", None, None)
    base = m.group(1).upper()
    a = m.group(2)
    a = None if a is None else (10 ** 9 if a.upper() == "MAX" else int(a))
    return base, a, int(m.group(3)) if m.group(3) else None


def to_text(v):
    if v is None:
        return None
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, datetime):
        # CONVERT(VARCHAR, datetime) default style 0: "Jul  4 1996 12:00AM"
        h = v.hour % 12 or 12
        return f"{v.strftime('%b')} {v.day:>2} {v.year} {h}:{v.minute:02d}{'AM' if v.hour < 12 else 'PM'}"
    if isinstance(v, float):
        return f"{v:.6g}" if abs(v) >= 1e-4 or v == 0 else repr(v)
    return str(v)


def coerce(v, typ):
    """Convert a value to a declared T-SQL type (assignment semantics)."""
    if v is None or not typ:
        return v
    base, a, b = typ
    try:
        if base in ("INT", "INTEGER", "SMALLINT", "TINYINT", "BIGINT"):
            if isinstance(v, str):
                v = v.strip()
                return int(Decimal(v)) if v else 0
            if isinstance(v, (date, datetime)):
                return v
            return int(v)                          # truncates toward zero
        if base in ("DECIMAL", "NUMERIC", "MONEY", "SMALLMONEY"):
            scale = 4 if base in ("MONEY", "SMALLMONEY") else (b or 0)
            d = Decimal(str(v)) if not isinstance(v, Decimal) else v
            return d.quantize(Decimal(1).scaleb(-scale), rounding=ROUND_HALF_UP)
        if base in ("FLOAT", "REAL", "DOUBLE"):
            return float(v)
        if base in ("VARCHAR", "NVARCHAR", "CHAR", "NCHAR", "TEXT", "NTEXT", "SYSNAME"):
            s = v if isinstance(v, str) else to_text(v)
            n = a if a is not None else (30 if base in ("VARCHAR", "NVARCHAR", "CHAR", "NCHAR") else None)
            if n is not None:
                s = s[:n]
            return s.rstrip(" ") if base in ("CHAR", "NCHAR") else s
        if base == "BIT":
            if isinstance(v, str):
                return v.strip().upper() in ("1", "TRUE")
            return bool(v)
        if base in ("DATETIME", "DATETIME2", "SMALLDATETIME"):
            if isinstance(v, datetime):
                return v
            if isinstance(v, date):
                return datetime(v.year, v.month, v.day)
            return datetime.fromisoformat(str(v))
        if base == "DATE":
            if isinstance(v, datetime):
                return v.date()
            if isinstance(v, date):
                return v
            return date.fromisoformat(str(v)[:10])
    except (ValueError, ArithmeticError) as e:
        raise TSQLError(f"cannot convert {v!r} to {typ}: {e}")
    return v


DUCK_TYPES = {
    "MONEY": "DECIMAL(19,4)", "SMALLMONEY": "DECIMAL(10,4)", "BIT": "BOOLEAN", "FLOAT": "DOUBLE",
    "REAL": "FLOAT", "DATETIME": "TIMESTAMP", "DATETIME2": "TIMESTAMP", "SMALLDATETIME": "TIMESTAMP",
    "NVARCHAR": "VARCHAR", "NCHAR": "VARCHAR", "CHAR": "VARCHAR", "NTEXT": "VARCHAR", "TEXT": "VARCHAR",
    "UNIQUEIDENTIFIER": "UUID", "TINYINT": "SMALLINT", "IMAGE": "BLOB", "VARBINARY": "BLOB",
}


# --- interpreter ---------------------------------------------------------------------

class Flow(Exception):
    def __init__(self, what):
        self.what = what


class Interpreter:
    def __init__(self, con, now="2026-11-28 12:00:00"):
        self.con = con
        self.now = now                  # GETDATE() and friends: fixed, so a run can be repeated
        self.procs = {}
        self.cursors = {}
        self.cache = {}
        self.char_columns = {}          # table -> {column: n} for CHAR/NCHAR (blank padding on export)
        self.statements = 0

    # names
    @staticmethod
    def temp_name(text):
        if text.startswith("##"):
            return "gtmp__" + text[2:]
        return "ltmp__" + text[1:]

    def object_exists(self, name):
        name = re.sub(r"^tempdb\.\.|^tempdb\.dbo\.|^dbo\.", "", name.strip(), flags=re.I)
        if name.startswith("#"):
            name = self.temp_name(name)
        r = self.con.execute(
            "SELECT 1 FROM information_schema.tables WHERE lower(table_name) = lower(?)", [name]).fetchone()
        return r is not None

    def rewrite_source(self, sql):
        """T-SQL text fixes before parsing: temp tables, OBJECT_ID, sequences."""
        out = []
        for t in tokenize(sql) if sql.strip() else []:
            out.append(t)
        # rebuild with substitutions, keeping the original spacing
        res, pos = [], 0
        toks = out
        k = 0
        while k < len(toks):
            t = toks[k]
            res.append(sql[pos:t.start])
            if t.kind == "temp":
                res.append(self.temp_name(t.text))
                pos = t.end
            elif t.kind == "word" and t.up == "OBJECT_ID" and k + 3 < len(toks) and toks[k + 1].text == "(":
                # OBJECT_ID('name' [, 'U'])
                j = k + 2
                name = toks[j].text
                while toks[j].text != ")":
                    j += 1
                lit = name[2:-1] if name.startswith("N'") else name[1:-1]
                res.append("1" if self.object_exists(lit) else "NULL")
                pos = toks[j].end
                k = j
            elif t.kind == "word" and t.up == "NEXT" and k + 3 < len(toks) and toks[k + 1].up == "VALUE" \
                    and toks[k + 2].up == "FOR":
                res.append(f"nextval('{clean_ident(toks[k + 3].text)}')")
                pos = toks[k + 3].end
                k += 3
            elif t.kind == "word" and t.up in ("GETDATE", "SYSDATETIME", "GETUTCDATE", "SYSUTCDATETIME") \
                    and k + 2 < len(toks) and toks[k + 1].text == "(" and toks[k + 2].text == ")":
                res.append(f"CAST('{self.now}' AS DATETIME)")
                pos = toks[k + 2].end
                k += 2
            elif t.kind == "word" and t.up == "CURRENT_TIMESTAMP":
                res.append(f"CAST('{self.now}' AS DATETIME)")
                pos = t.end
            elif t.kind == "word" and t.up == "NEWID" and k + 2 < len(toks) and toks[k + 1].text == "(" \
                    and toks[k + 2].text == ")":
                res.append("CAST(FLOOR(RANDOM() * 2147483647) AS BIGINT)")
                pos = toks[k + 2].end
                k += 2
            elif t.kind == "var" and t.text.upper() == "@@FETCH_STATUS":
                res.append("@__fetch_status")
                pos = t.end
            elif t.kind == "var" and t.text.upper() == "@@ROWCOUNT":
                res.append("@__rowcount")
                pos = t.end
            else:
                res.append(t.text)
                pos = t.end
            k += 1
        res.append(sql[pos:])
        return "".join(res)

    # translation
    def translate(self, sql, var_types):
        key = (sql, tuple(sorted((k, v[0]) for k, v in var_types.items())))
        hit = self.cache.get(key)
        if hit is not None:
            return hit
        src = self.rewrite_source(sql)
        try:
            tree = sqlglot.parse_one(src, read="tsql")
        except sqlglot.errors.ParseError as e:
            raise TSQLError(f"parse error: {e}\n{src}")
        tree = self.fix_tree(tree, var_types)
        out = tree.sql(dialect="duckdb")
        params = sorted(set(re.findall(r"\$(\w+)", out)))
        # $name must not be confused with $ inside strings: rebuild via the tree
        result = (out, params, src)
        if "OBJECT_ID" not in sql.upper() and "nextval" not in src:
            self.cache[key] = result
        return result

    def column_types(self):
        if not hasattr(self, "_coltypes") or self._coltypes_dirty:
            rows = self.con.execute("SELECT lower(column_name), data_type FROM information_schema.columns").fetchall()
            types = {}
            for c, t in rows:
                types.setdefault(c, set()).add(t.upper())
            self._coltypes = types
            self._coltypes_dirty = False
        return self._coltypes

    def kind_of(self, node, var_types, aliases):
        """'text', 'int', 'num' or None for an expression node."""
        if isinstance(node, exp.Paren):
            return self.kind_of(node.this, var_types, aliases)
        if isinstance(node, exp.Literal):
            if node.is_string:
                return "text"
            return "int" if re.fullmatch(r"\d+", node.this) else "num"
        if isinstance(node, (exp.DPipe, exp.Concat)) or isinstance(node, TEXT_FUNCS):
            return "text"
        if isinstance(node, exp.Anonymous) and node.name.upper() in TEXT_FUNC_NAMES:
            return "text"
        if isinstance(node, (exp.Cast, exp.TryCast)):
            t = node.to.this
            if t in exp.DataType.TEXT_TYPES:
                return "text"
            if t in exp.DataType.INTEGER_TYPES:
                return "int"
            if t in exp.DataType.REAL_TYPES or t in (exp.DataType.Type.DECIMAL,):
                return "num"
            return None
        if isinstance(node, exp.Coalesce):
            return self.kind_of(node.this, var_types, aliases)
        if isinstance(node, exp.Case):
            for ifs in node.args.get("ifs") or []:
                k = self.kind_of(ifs.args.get("true"), var_types, aliases)
                if k:
                    return k
            return self.kind_of(node.args.get("default"), var_types, aliases) if node.args.get("default") else None
        if isinstance(node, (exp.Placeholder, exp.Parameter)) or (isinstance(node, exp.Var)):
            name = "@" + node.name.lower().lstrip("@$")
            t = var_types.get(name)
            if t:
                b = t[0]
                if b in ("VARCHAR", "NVARCHAR", "CHAR", "NCHAR", "TEXT", "NTEXT", "SYSNAME"):
                    return "text"
                if b in ("INT", "INTEGER", "SMALLINT", "TINYINT", "BIGINT", "BIT"):
                    return "int"
                return "num"
            return None
        if isinstance(node, exp.Column):
            types = self.column_types().get(node.name.lower())
            if types:
                if all(t.startswith("VARCHAR") or t == "BLOB" for t in types):
                    return "text"
                if all(t in ("INTEGER", "SMALLINT", "BIGINT", "TINYINT", "HUGEINT", "BOOLEAN") for t in types):
                    return "int"
                if all(not t.startswith("VARCHAR") for t in types):
                    return "num"
            alias = aliases.get(node.name.lower())
            if alias is not None:
                return self.kind_of(alias, var_types, aliases)
            return None
        if isinstance(node, exp.Add):
            a, b = self.kind_of(node.left, var_types, aliases), self.kind_of(node.right, var_types, aliases)
            if "text" in (a, b):
                return "text"
            if a == b == "int":
                return "int"
            return "num" if a and b else None
        if isinstance(node, (exp.Sub, exp.Mul, exp.Mod)):
            a, b = self.kind_of(node.left, var_types, aliases), self.kind_of(node.right, var_types, aliases)
            return "int" if a == b == "int" else ("num" if a and b else None)
        if isinstance(node, (exp.Div, exp.IntDiv)):
            a, b = self.kind_of(node.left, var_types, aliases), self.kind_of(node.right, var_types, aliases)
            return "int" if a == b == "int" else ("num" if a and b else None)
        if isinstance(node, (exp.Length, exp.StrPosition, exp.Year, exp.Month, exp.Day, exp.DateDiff,
                             exp.Count)):
            return "int"
        if isinstance(node, (exp.Round, exp.Abs, exp.Floor, exp.Ceil, exp.Sqrt, exp.Pow, exp.Ln, exp.Log,
                             exp.Exp, exp.Avg, exp.Sum, exp.Max, exp.Min)):
            inner = self.kind_of(node.this, var_types, aliases) if node.this is not None else None
            if isinstance(node, (exp.Abs, exp.Floor, exp.Ceil, exp.Max, exp.Min, exp.Sum)) and inner == "int":
                return "int"
            if isinstance(node, (exp.Max, exp.Min)) and inner == "text":
                return "text"
            return "num"
        return None

    def fix_tree(self, tree, var_types):
        aliases = {}
        for sel in tree.find_all(exp.Select):
            for e in sel.expressions:
                if isinstance(e, exp.Alias):
                    aliases[e.alias.lower()] = e.this

        def fix(node):
            if isinstance(node, exp.Add):
                if self.kind_of(node.left, var_types, aliases) == "text" or \
                        self.kind_of(node.right, var_types, aliases) == "text":
                    return exp.DPipe(this=node.left, expression=node.right, safe=False)
            if isinstance(node, exp.Div):
                if self.kind_of(node.left, var_types, aliases) == "int" and \
                        self.kind_of(node.right, var_types, aliases) == "int":
                    return exp.Cast(this=exp.IntDiv(this=node.left, expression=node.right),
                                    to=exp.DataType.build("BIGINT"))
            if isinstance(node, exp.Length) and not node.args.get("_rtrim"):
                inner = node.this
                if not (isinstance(inner, exp.Anonymous) and inner.name.upper() == "RTRIM"):
                    return exp.Length(this=exp.Anonymous(this="RTRIM", expressions=[exp.Cast(
                        this=inner, to=exp.DataType.build("VARCHAR"))]), _rtrim=True)
            if isinstance(node, exp.DataType):
                name = node.sql(dialect="tsql").upper()
                base = re.match(r"\w+", name).group(0) if re.match(r"\w+", name) else name
                if node.this == exp.DataType.Type.FLOAT or base == "FLOAT":
                    return exp.DataType.build("DOUBLE")
                if base in DUCK_TYPES and base not in ("FLOAT",):
                    return exp.DataType.build(DUCK_TYPES[base], dialect="duckdb")
                if node.this in (exp.DataType.Type.MONEY,):
                    return exp.DataType.build("DECIMAL(19,4)")
                if node.this in (exp.DataType.Type.SMALLMONEY,):
                    return exp.DataType.build("DECIMAL(10,4)")
                if node.this == exp.DataType.Type.BIT:
                    return exp.DataType.build("BOOLEAN")
            return node

        # sqlglot does not descend into a node it has just replaced, so repeat until nothing changes
        out = tree.transform(fix, copy=True)
        for _ in range(10):
            before = out.sql(dialect="duckdb")
            out = out.transform(fix, copy=False)
            if out.sql(dialect="duckdb") == before:
                break
        return out

    # execution
    def run_script(self, script, name=""):
        for batch in split_batches(script):
            if not batch.strip():
                continue
            try:
                stmts = Parser(batch).parse_block()
            except (TSQLError, IndexError, AttributeError) as e:
                raise TSQLError(f"{name}: cannot parse batch: {e}\n{batch[:400]}")
            scope = {"vars": {}, "types": {}}
            try:
                self.run_block(stmts, scope)
            except Flow:
                pass

    def run_block(self, stmts, scope):
        for s in stmts:
            self.run(s, scope)

    def params_for(self, names, scope):
        p = {}
        for n in names:
            key = "@" + n.lower()
            if key == "@__fetch_status":
                p[n] = scope.get("fetch_status", -1)
            elif key == "@__rowcount":
                p[n] = scope.get("rowcount", 0)
            elif key in scope["vars"]:
                p[n] = scope["vars"][key]
            else:
                raise TSQLError(f"undeclared variable {key}")
        return p

    def eval_query(self, sql, scope, fetch=True):
        out, params, src = self.translate(sql, scope["types"])
        self.statements += 1
        try:
            cur = self.con.execute(out, self.params_for(params, scope)) if params else self.con.execute(out)
        except duckdb.Error as e:
            raise TSQLError(f"{type(e).__name__}: {e}\nT-SQL: {sql}\nDuckDB: {out}")
        if fetch:
            return cur.fetchall()
        return None

    def eval_scalar(self, expr, scope):
        rows = self.eval_query(f"SELECT {expr}", scope)
        return rows[0][0] if rows else None

    def eval_cond(self, cond, scope):
        v = self.eval_scalar(f"CASE WHEN {cond} THEN 1 ELSE 0 END", scope)
        return v == 1

    def run(self, s, scope):
        k = s.kind
        if k == "noop":
            return
        if k == "block":
            return self.run_block(s.body, scope)
        if k == "if":
            if self.eval_cond(s.cond, scope):
                self.run(s.then, scope)
            elif s.other is not None:
                self.run(s.other, scope)
            return
        if k == "while":
            guard = 0
            while self.eval_cond(s.cond, scope):
                guard += 1
                if guard > 1_000_000:
                    raise TSQLError("WHILE loop does not end")
                try:
                    self.run(s.body, scope)
                except Flow as f:
                    if f.what == "break":
                        break
                    if f.what == "continue":
                        continue
                    raise
            return
        if k in ("break", "continue", "return"):
            raise Flow(k)
        if k == "declare":
            for var, typ, init in s.decls:
                t = parse_type(typ)
                scope["types"][var] = t
                scope["vars"][var] = coerce(self.eval_scalar(init, scope), t) if init else None
            return
        if k == "assign":
            if s.tail:
                rows = self.eval_query("SELECT " + ", ".join(s.exprs) + " " + s.tail, scope)
                if not rows:
                    return                                   # no row: variables keep their values
                row = rows[-1]
            else:
                row = self.eval_query("SELECT " + ", ".join(s.exprs), scope)[0]
            for var, val in zip(s.targets, row):
                if var not in scope["vars"]:
                    raise TSQLError(f"undeclared variable {var}")
                scope["vars"][var] = coerce(val, scope["types"].get(var))
            return
        if k == "cursor":
            self.cursors[s.name] = {"query": s.query, "rows": None, "pos": 0}
            return
        if k == "open":
            c = self.cursors[s.name]
            c["rows"] = self.eval_query(c["query"], scope)
            c["pos"] = 0
            return
        if k == "fetch":
            c = self.cursors[s.name]
            if c["rows"] is None or c["pos"] >= len(c["rows"]):
                scope["fetch_status"] = -1
                return
            row = c["rows"][c["pos"]]
            c["pos"] += 1
            for var, val in zip(s.targets, row):
                scope["vars"][var] = coerce(val, scope["types"].get(var))
            scope["fetch_status"] = 0
            return
        if k == "dealloc":
            self.cursors.pop(s.name, None)
            return
        if k == "proc":
            self.procs[s.name] = s.body
            return
        if k == "exec":
            body = self.procs.get(s.name)
            if body is None:
                raise TSQLError(f"unknown procedure {s.name}")
            stmts = Parser(body).parse_block()
            inner = {"vars": {}, "types": {}}
            try:
                self.run_block(stmts, inner)
            except Flow as f:
                if f.what != "return":
                    raise
            return
        if k == "try":
            try:
                self.run_block(s.body, scope)
            except TSQLError:
                self.run_block(s.handler, scope)
            return
        if k == "sql":
            return self.run_sql(s.sql, scope)
        raise TSQLError(f"unknown statement {k}")

    def run_sql(self, sql, scope):
        up = sql.lstrip().upper()
        m = re.match(r"CREATE\s+(OR\s+ALTER\s+)?VIEW\s+(\S+)\s+AS\b(.*)$", sql.strip(), re.S | re.I)
        if m:
            name = clean_ident(m.group(2))
            if self.object_exists(name):
                self.con.execute(f'DROP VIEW IF EXISTS "{name}"')
            sql = f"CREATE VIEW {m.group(2)} AS {m.group(3)}"
        m = re.match(r"(?:ALTER)\s+VIEW\s+(\S+)\s+AS\b(.*)$", sql.strip(), re.S | re.I)
        if m:
            self.con.execute(f'DROP VIEW IF EXISTS "{clean_ident(m.group(1))}"')
            sql = f"CREATE VIEW {m.group(1)} AS {m.group(2)}"
        m = re.match(r"DROP\s+(TABLE|VIEW|PROCEDURE|PROC)\s+(IF\s+EXISTS\s+)?(.+?)\s*;?\s*$", sql.strip(), re.S | re.I)
        if m:
            what = m.group(1).upper()
            for name in m.group(3).split(","):
                name = name.strip()
                if what in ("PROCEDURE", "PROC"):
                    self.procs.pop(clean_ident(name).lower(), None)
                    continue
                if name.startswith("#"):
                    name = self.temp_name(name)
                name = clean_ident(name)
                self.con.execute(f'DROP {what} IF EXISTS "{name}"')
                self.char_columns.pop(name.lower(), None)
            self._coltypes_dirty = True
            return
        if up.startswith("CREATE TABLE"):
            self.note_char_columns(sql)
        if up.startswith("TRUNCATE TABLE"):
            name = sql.strip().rstrip(";").split()[-1]
            name = self.temp_name(name) if name.startswith("#") else clean_ident(name)
            self.con.execute(f'DELETE FROM "{name}"')
            return
        self.eval_query(sql, scope, fetch=False)
        if up.startswith(("CREATE", "ALTER", "DROP")):
            self._coltypes_dirty = True

    def note_char_columns(self, sql):
        m = re.match(r"\s*CREATE\s+TABLE\s+(\S+)\s*\((.*)\)\s*;?\s*$", sql, re.S | re.I)
        if not m:
            return
        name = m.group(1)
        name = self.temp_name(name) if name.startswith("#") else clean_ident(name)
        chars = {}
        for col, typ, n in re.findall(r"(\[?\w+\]?)\s+N?(CHAR)\s*\(\s*(\d+)\s*\)", m.group(2), re.I):
            chars[clean_ident(col).lower()] = int(n)
        self.char_columns[name.lower()] = chars
