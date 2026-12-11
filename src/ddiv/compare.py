"""Comparison of a target result with the PostgreSQL reference.

Two levels:
  value equality  the values mean the same thing (2 == 2.0, DATE 2024-01-01 == '2024-01-01',
                  a timestamp at midnight == that date, floats equal to 1e-12 relative)
  type equality   the values also have the same type class (int, decimal, float, text, ...)
A value difference is a silent wrong answer. A type-only difference is reported separately.

strict=True replaces the tolerance for numbers: two doubles must be equal, an integral exact
value (integer or decimal) compared with a double must equal that double exactly (so an integer
above 2**53 rounded to a double is a difference), and a non-integral decimal must round to the
same double. The main results use the lenient mode; strict mode is reported as a check.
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


def _exact_vs_float(x, f):
    """Strict equality of an exact number (int or Decimal) and a double."""
    if x.is_nan() or math.isnan(f):
        return x.is_nan() and math.isnan(f)
    if x.is_infinite() or math.isinf(f):
        return float(x) == f
    if x == x.to_integral_value():
        return Decimal(f) == x
    return float(x) == f


def value_eq(a, b, strict=False):
    if a is None or b is None:
        return a is None and b is None
    na, nb = _num(a), _num(b)
    if na is not None and nb is not None:
        if strict and isinstance(na, float) != isinstance(nb, float):
            return _exact_vs_float(nb, na) if isinstance(na, float) else _exact_vs_float(na, nb)
        if isinstance(na, float) or isinstance(nb, float):
            fa, fb = float(na), float(nb)
            if math.isnan(fa) or math.isnan(fb):
                return math.isnan(fa) and math.isnan(fb)
            if math.isinf(fa) or math.isinf(fb):
                return fa == fb
            if strict:
                return fa == fb
            return abs(fa - fb) <= FLOAT_RTOL * max(abs(fa), abs(fb)) or fa == fb
        if na.is_nan() or nb.is_nan():
            return na.is_nan() and nb.is_nan()
        return na == nb
    temporal = (dt.date, dt.datetime)
    if isinstance(a, temporal) or isinstance(b, temporal):
        ta, tb = _ts_from(a), _ts_from(b)
        return ta is not None and ta == tb
    if isinstance(a, dt.timedelta) and isinstance(b, dt.timedelta):
        return a == b
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(value_eq(x, y, strict) for x, y in zip(a, b))
    if isinstance(a, str) and isinstance(b, str):
        return a == b
    return False


def compare(ref_rows, got_rows, strict=False):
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
            if not value_eq(x, y, strict):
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


def classify(ref_rows, ref_err, got_rows, got_err, strict=False):
    """Outcome of one pair, as recorded by run.py. Returns (outcome, detail)."""
    if ref_err and got_err:
        return "agree_error", None
    if ref_err:
        return "masked_error", None
    if got_err:
        return "target_error", None
    return compare(ref_rows, got_rows, strict)
