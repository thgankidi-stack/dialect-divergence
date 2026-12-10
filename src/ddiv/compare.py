"""Comparison of a target result with the PostgreSQL reference.

Two levels:
  value equality  the values mean the same thing (2 == 2.0, DATE 2024-01-01 == '2024-01-01',
                  a timestamp at midnight == that date, floats equal to 1e-12 relative)
  type equality   the values also have the same type class (int, decimal, float, text, ...)
A value difference is a silent wrong answer. A type-only difference is reported separately.
"""
import datetime as dt
import math
import re
from decimal import Decimal

FLOAT_RTOL = 1e-12
_TS = re.compile(r"^\d{4}-\d{2}-\d{2}([ T]\d{2}:\d{2}:\d{2}(\.\d+)?)?([+-]\d{2}(:?\d{2})?|Z)?$")


def tclass(v):
    if v is None:
        return None
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, int):
        return "int"
    if isinstance(v, Decimal):
        return "decimal"
    if isinstance(v, float):
        return "float"
    if isinstance(v, str):
        return "text"
    if isinstance(v, dt.datetime):
        return "timestamp"
    if isinstance(v, dt.date):
        return "date"
    if isinstance(v, dt.timedelta):
        return "interval"
    if isinstance(v, (list, tuple)):
        return "array"
    return type(v).__name__


def _ts_from(v):
    """date, datetime or ISO text -> naive UTC datetime (None if not temporal)."""
    if isinstance(v, dt.datetime):
        if v.tzinfo is not None:
            v = v.astimezone(dt.timezone.utc).replace(tzinfo=None)
        return v
    if isinstance(v, dt.date):
        return dt.datetime(v.year, v.month, v.day)
    if isinstance(v, str) and _TS.match(v.strip()):
        s = v.strip().replace("T", " ").replace("Z", "+00:00")
        if re.search(r"[+-]\d{2}$", s):
            s += ":00"
        try:
            return _ts_from(dt.datetime.fromisoformat(s))
        except ValueError:
            return None
    return None


def _num(v):
    if isinstance(v, bool):
        return Decimal(int(v))
    if isinstance(v, (int, Decimal)):
        return Decimal(v)
    if isinstance(v, float):
        return v
    return None


def value_eq(a, b):
    if a is None or b is None:
        return a is None and b is None
    na, nb = _num(a), _num(b)
    if na is not None and nb is not None:
        if isinstance(na, float) or isinstance(nb, float):
            fa, fb = float(na), float(nb)
            if math.isnan(fa) or math.isnan(fb):
                return math.isnan(fa) and math.isnan(fb)
            if math.isinf(fa) or math.isinf(fb):
                return fa == fb
            return abs(fa - fb) <= FLOAT_RTOL * max(abs(fa), abs(fb)) or fa == fb
        return na == nb
    temporal = (dt.date, dt.datetime)
    if isinstance(a, temporal) or isinstance(b, temporal):
        ta, tb = _ts_from(a), _ts_from(b)
        return ta is not None and ta == tb
    if isinstance(a, dt.timedelta) and isinstance(b, dt.timedelta):
        return a == b
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(value_eq(x, y) for x, y in zip(a, b))
    if isinstance(a, str) and isinstance(b, str):
        return a == b
    return False


def compare(ref_rows, got_rows):
    """Return (status, detail). status: agree | type_only | silent_rows | silent_value."""
    if len(ref_rows) != len(got_rows):
        return "silent_rows", {"ref_rows": len(ref_rows), "got_rows": len(got_rows)}
    cells = bad = 0
    type_pairs = set()
    first = None
    for ri, (r, g) in enumerate(zip(ref_rows, got_rows)):
        if len(r) != len(g):
            return "silent_rows", {"ref_cols": len(r), "got_cols": len(g)}
        for ci, (x, y) in enumerate(zip(r, g)):
            cells += 1
            if not value_eq(x, y):
                bad += 1
                if first is None:
                    first = {"row": ri, "col": ci, "ref": repr(x), "got": repr(y)}
            else:
                tx, ty = tclass(x), tclass(y)
                if tx and ty and tx != ty:
                    type_pairs.add(f"{tx}->{ty}")
    if bad:
        return "silent_value", {"cells": cells, "bad_cells": bad, "first": first}
    if type_pairs:
        return "type_only", {"cells": cells, "type_pairs": sorted(type_pairs)}
    return "agree", {"cells": cells}
