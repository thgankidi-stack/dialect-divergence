"""Check plain translation on DuckDB's independently authored TPC-H queries."""
import argparse
from collections import Counter
import datetime as dt
from decimal import Decimal
import json

import duckdb

from . import compare, engines
from .run import _err


def load_tables(duck, pg, sqlite):
    """Copy the generated rows, preserving exact numeric and date types on PostgreSQL."""
    counts = {}
    for (table,) in duck.execute("SHOW TABLES").fetchall():
        columns = duck.execute(f"DESCRIBE {table}").fetchall()
        pg_columns = ", ".join(f"{name} {kind}" for name, kind, *_ in columns)
        sqlite_columns = ", ".join(
            f"{name} {'TEXT' if kind in {'DATE', 'VARCHAR'} else 'NUMERIC'}"
            for name, kind, *_ in columns
        )
        rows = duck.execute(f"SELECT * FROM {table}").fetchall()
        counts[table] = len(rows)
        pg.con.execute(f"CREATE TEMP TABLE {table} ({pg_columns})")
        with pg.con.cursor() as cursor:
            with cursor.copy(f"COPY {table} FROM STDIN") as copy:
                for row in rows:
                    copy.write_row(row)
        sqlite.con.execute(f"CREATE TEMP TABLE {table} ({sqlite_columns})")
        slots = ", ".join("?" for _ in columns)
        sqlite.con.executemany(
            f"INSERT INTO {table} VALUES ({slots})",
            (tuple(str(cell) if isinstance(cell, (Decimal, dt.date)) else cell for cell in row)
             for row in rows),
        )
        for name, *_ in columns:
            if name.endswith("key"):
                sqlite.con.execute(f"CREATE INDEX {name}_idx ON {table} ({name})")
                pg.con.execute(f"CREATE INDEX {name}_idx ON {table} ({name})")
    return counts


def result(reference, target, *, strict=False):
    """Compare result multisets, including duplicate multiplicities."""
    order_outcome, detail = compare.compare(reference, target, strict=strict)
    if order_outcome != "silent_value" or len(reference) != len(target):
        return order_outcome, detail, False
    remaining = target.copy()
    ordered_matches = []
    for ref_row in reference:
        match = next((i for i, row in enumerate(remaining)
                      if compare.compare([ref_row], [row], strict=strict)[0] in {"agree", "type_only"}), None)
        if match is None:
            return order_outcome, detail, False
        ordered_matches.append(remaining.pop(match))
    outcome, detail = compare.compare(reference, ordered_matches, strict=strict)
    return outcome, detail, True


def main(output, extension_directory):
    ref, duck, lite = engines.Postgres(), engines.DuckDB(), engines.SQLite()
    loader = duckdb.connect(config={"extension_directory": extension_directory})
    loader.execute("LOAD tpch")
    loader.execute("CALL dbgen(sf=0.01)")
    counts = load_tables(loader, ref, lite)
    duck.con.close()
    duck.con = loader
    ref.con.execute("SET statement_timeout = '15s'")
    runs = []
    for number, sql in loader.execute("SELECT query_nr, query FROM tpch_queries() ORDER BY query_nr").fetchall():
        print(f"TPC-H query {number}", flush=True)
        reference, source_error = None, None
        try:
            reference = ref.run(sql)
        except Exception as error:
            source_error = _err(error)
        for name, engine in (("duckdb", duck), ("sqlite", lite)):
            for mode in ("raw", "plain"):
                record = {"query": number, "target": name, "mode": mode, "postgresql": sql,
                          "source_error": source_error}
                try:
                    target_sql, warnings = engines.translate(sql, name + "+raw" if mode == "raw" else name)
                except Exception as error:
                    record.update(outcome="translate_error", error=_err(error))
                else:
                    record.update(sql=target_sql, warnings=warnings)
                    try:
                        target = engine.run(target_sql)
                    except Exception as error:
                        record.update(outcome="agree_error" if source_error else "target_error",
                                      error=_err(error))
                    else:
                        if source_error:
                            record.update(outcome="masked_error")
                        else:
                            outcome, detail, order_only = result(reference, target)
                            strict_outcome, strict_detail, strict_order_only = result(
                                reference, target, strict=True
                            )
                            record.update(outcome=outcome, detail=detail, order_only=order_only,
                                          strict_outcome=strict_outcome, strict_detail=strict_detail,
                                          strict_order_only=strict_order_only)
                runs.append(record)
    with open(output, "w", encoding="utf-8") as file:
        json.dump({"scale_factor": 0.01, "table_rows": counts,
                   "engines": {"postgres": ref.version(), "duckdb": duck.version(), "sqlite": lite.version()},
                   "sqlglot": engines.sqlglot.__version__, "runs": runs}, file, indent=2)
    print(Counter((r["target"], r["mode"], r["outcome"]) for r in runs))
    print("PostgreSQL reference errors:", sorted({r["query"] for r in runs if r["source_error"]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output")
    parser.add_argument("extension_directory")
    args = parser.parse_args()
    main(args.output, args.extension_directory)
