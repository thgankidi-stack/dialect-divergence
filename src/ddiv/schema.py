"""The test table `t`, loaded identically into every engine.

Rows hold edge values for each type (NULL, zero, negatives, half-way rounding values,
month ends, leap days, mixed case, empty and padded strings). No row makes a query fail
in PostgreSQL by itself: divisors (j) are never zero and no arithmetic on the data overflows.
Errors are tested by the literal-only templates in generator.py.
"""
import datetime as dt
from decimal import Decimal

D = dt.date
T = dt.datetime

COLUMNS = [  # name, PostgreSQL/DuckDB type, SQLite type
    ("id", "INTEGER", "INTEGER"),
    ("i", "INTEGER", "INTEGER"),
    ("j", "INTEGER", "INTEGER"),
    ("b", "BIGINT", "INTEGER"),
    ("n", "NUMERIC(12,4)", "NUMERIC"),
    ("f", "DOUBLE PRECISION", "REAL"),
    ("s", "TEXT", "TEXT"),
    ("s2", "TEXT", "TEXT"),
    ("d", "DATE", "TEXT"),
    ("ts", "TIMESTAMP", "TEXT"),
    ("bo", "BOOLEAN", "INTEGER"),
]

ROWS = [
    (1, 7, 2, 10, Decimal("2.5000"), 2.5, "abc", "b", D(2024, 1, 31), T(2024, 1, 31, 10, 30), True),
    (2, -7, -3, -10, Decimal("-2.5000"), -2.5, "ABC", "B", D(2024, 2, 29), T(2024, 2, 29, 23, 59, 59), False),
    (3, 0, 4, 0, Decimal("0.0000"), 0.0, "", "", D(2001, 5, 1), T(2001, 1, 1), True),
    (4, None, None, None, None, None, None, None, None, None, None),
    (5, 1, 1, 9007199254740993, Decimal("0.0050"), 1e-9, "héllo", "l", D(1999, 12, 31),
     T(1999, 12, 31, 23, 59, 59, 999000), True),
    (6, 15, 7, -1, Decimal("3.4550"), 3.455, " a b ", "a", D(2023, 3, 31), T(2023, 3, 31, 12), False),
    (7, 100, 8, 123456789012, Decimal("-0.5000"), -0.5, "Zebra", "z", D(2000, 2, 29), T(2000, 2, 29, 6), True),
    (8, -1, 5, 2, Decimal("1.5000"), 1.5, "a%b_c", "%", D(2024, 12, 31), T(2024, 12, 31), False),
    (9, 3, -2, 5, Decimal("0.1000"), 0.1, "abc ", "c", D(2020, 1, 5), T(2020, 1, 5, 0, 0, 1), True),
]

INT_COLS = ["i", "j"]
NUM_COLS = ["n"]
FLOAT_COLS = ["f"]
BIG_COLS = ["b"]
STR_COLS = ["s", "s2"]
DATE_COLS = ["d"]
TS_COLS = ["ts"]
BOOL_COLS = ["bo"]


def ddl(sqlite=False):
    cols = ", ".join(f"{c} {lt if sqlite else pt}" for c, pt, lt in COLUMNS)
    return f"CREATE TABLE t ({cols})"


def pg_text(v):
    """Date/timestamp as PostgreSQL prints it (no trailing fractional zeros)."""
    if isinstance(v, dt.datetime):
        s = v.isoformat(sep=" ")
        return s.rstrip("0").rstrip(".") if "." in s else s
    return v.isoformat()


def sqlite_rows():
    """SQLite has no date, timestamp, decimal or boolean types: store ISO text, text decimals, 0/1."""
    out = []
    for r in ROWS:
        row = []
        for v in r:
            if isinstance(v, bool):
                row.append(int(v))
            elif isinstance(v, (dt.date, dt.datetime)):
                row.append(pg_text(v))
            elif isinstance(v, Decimal):
                row.append(str(v))
            else:
                row.append(v)
        out.append(tuple(row))
    return out


def arrow_table():
    import pyarrow as pa
    cols = list(zip(*ROWS))
    types = [pa.int32(), pa.int32(), pa.int32(), pa.int64(), pa.decimal128(12, 4), pa.float64(),
             pa.string(), pa.string(), pa.date32(), pa.timestamp("us"), pa.bool_()]
    return pa.table({c[0]: pa.array(list(v), type=ty) for c, v, ty in zip(COLUMNS, cols, types)})
