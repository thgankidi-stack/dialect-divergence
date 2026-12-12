"""Engine runners and the sqlglot translation step.

Every runner loads table t once and returns rows as lists of Python values, or raises.
Sessions are fixed to UTC so that results do not depend on the machine's time zone.
"""
import logging
import os
import sqlite3
import warnings

warnings.filterwarnings("ignore")

import datafusion
import duckdb
import psycopg
import sqlglot

from . import schema as S

# target name -> sqlglot write dialect (None: the PostgreSQL text is sent unchanged)
DIALECT = {
    "pg_roundtrip": "postgres",
    "duckdb": "duckdb",
    "sqlite": "sqlite",
    "datafusion": None,
    "snowflake": "snowflake",
}

PG_DSN = os.environ.get("DDIV_PG_DSN", "host=localhost port=55432 user=postgres dbname=postgres")


class _Capture(logging.Handler):
    def __init__(self):
        super().__init__(logging.WARNING)
        self.messages = []

    def emit(self, record):
        self.messages.append(record.getMessage())


SQLGLOT_SCHEMA = {"t": {c: ty.replace("NUMERIC", "DECIMAL").replace("DOUBLE PRECISION", "DOUBLE")
                         for c, ty, _ in S.COLUMNS}}


def split_target(target):
    """'duckdb+schema' -> ('duckdb', 'schema')."""
    base, _, mode = target.partition("+")
    if mode not in {"", "schema", "raw"}:
        raise ValueError(f"unknown target mode: {target}")
    return base, mode


def translate(sql_pg, target):
    """Return (sql, warnings).

    Plain mode calls sqlglot.transpile with default settings, as a typical user would.
    Schema mode first qualifies the query and annotates expression types from the table schema,
    so that type-dependent rewrites (such as integer division) can fire.
    """
    base, mode = split_target(target)
    dialect = DIALECT[base]
    if dialect is None or mode == "raw":
        return sql_pg, []
    cap = _Capture()
    log = logging.getLogger("sqlglot")
    log.addHandler(cap)
    try:
        if mode == "schema":
            from sqlglot.optimizer.annotate_types import annotate_types
            from sqlglot.optimizer.qualify import qualify
            e = sqlglot.parse_one(sql_pg, read="postgres")
            e = qualify(e, schema=SQLGLOT_SCHEMA, dialect="postgres")
            e = annotate_types(e, schema=SQLGLOT_SCHEMA)
            out = [e.sql(dialect=dialect)]
        else:
            out = sqlglot.transpile(sql_pg, read="postgres", write=dialect)
    finally:
        log.removeHandler(cap)
    if len(out) != 1:
        raise ValueError(f"expected one statement, got {len(out)}")
    return out[0], cap.messages


class Postgres:
    name = "postgres"

    def __init__(self):
        self.con = psycopg.connect(PG_DSN, autocommit=True)
        self.con.execute("SET TimeZone = 'UTC'")
        self.con.execute(S.ddl().replace("CREATE TABLE", "CREATE TEMP TABLE", 1))
        with self.con.cursor() as cur:
            cur.executemany(f"INSERT INTO t VALUES ({', '.join(['%s'] * len(S.COLUMNS))})", S.ROWS)

    def run(self, sql):
        with self.con.cursor() as cur:
            cur.execute(sql)
            return [list(r) for r in cur.fetchall()]

    def version(self):
        return self.con.execute("SELECT version()").fetchone()[0]


class DuckDB:
    name = "duckdb"

    def __init__(self):
        self.con = duckdb.connect()
        self.con.execute("SET TimeZone = 'UTC'")
        self.con.execute(S.ddl())
        self.con.executemany(f"INSERT INTO t VALUES ({', '.join(['?'] * len(S.COLUMNS))})", S.ROWS)

    def run(self, sql):
        return [list(r) for r in self.con.execute(sql).fetchall()]

    def version(self):
        return duckdb.__version__


class SQLite:
    name = "sqlite"

    def __init__(self):
        self.con = sqlite3.connect(":memory:")
        self.con.execute(S.ddl(sqlite=True))
        self.con.executemany(f"INSERT INTO t VALUES ({', '.join(['?'] * len(S.COLUMNS))})", S.sqlite_rows())

    def run(self, sql):
        return [list(r) for r in self.con.execute(sql).fetchall()]

    def version(self):
        return sqlite3.sqlite_version


class DataFusion:
    name = "datafusion"

    def __init__(self):
        self.ctx = datafusion.SessionContext()
        self.ctx.register_record_batches("t", [S.arrow_table().to_batches()])

    def run(self, sql):
        tbl = self.ctx.sql(sql).to_arrow_table()
        cols = [c.to_pylist() for c in tbl.columns]
        return [list(r) for r in zip(*cols)] if cols else []

    def version(self):
        return datafusion.__version__


RUNNERS = {"postgres": Postgres, "pg_roundtrip": Postgres, "duckdb": DuckDB, "sqlite": SQLite,
           "datafusion": DataFusion}
