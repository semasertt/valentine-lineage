"""A fresh Northwind database prepared like the benchmark tool does
(src/benchmark_tool/queries.py: create_lineage_structure)."""

import hashlib
import os
import tempfile

import duckdb

import northwind


def snapshot(script):
    """Northwind loaded once and kept as Parquet in the temp folder (keyed by the script's hash)."""
    digest = hashlib.sha256(open(script, "rb").read()).hexdigest()[:12]
    SNAPSHOT = os.path.join(tempfile.gettempdir(), f"northwind_snapshot_{digest}")
    if not os.path.exists(SNAPSHOT):
        con, _ = northwind.load(script)
        con.execute(f"EXPORT DATABASE '{SNAPSHOT}' (FORMAT PARQUET)")
        con.close()
    return SNAPSHOT


def new_database(script, seed=0.42):
    con = duckdb.connect(config={"threads": 1})          # one thread: rows always come in the same order
    con.execute(f"IMPORT DATABASE '{snapshot(script)}'")
    con.execute("""CREATE TABLE DataLineage (
        SourceName VARCHAR, SourcePKName VARCHAR, SourceID VARCHAR,
        TargetName VARCHAR, TargetPKName VARCHAR, TargetID VARCHAR)""")
    con.execute("CREATE SEQUENCE GlobalIDSequence START WITH 1 INCREMENT BY 1")
    # CHECKSUM(x): SQL Server's hash is not documented; a deterministic 32-bit hash stands in for it
    con.execute("CREATE MACRO checksum(x) AS CAST((hash(CAST(x AS VARCHAR)) % 4294967296) AS BIGINT) - 2147483648")
    con.execute(f"SELECT setseed({seed})")
    return con
