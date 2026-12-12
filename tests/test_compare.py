"""Positive and negative controls for the comparator and the outcome classification.

Each case is a deliberately constructed pair of results with a known expected outcome, in the
lenient mode used for the paper's counts and in the strict mode. Run from the repository root:
    python tests/test_compare.py
"""
import datetime as dt
import os
import sys
from decimal import Decimal

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from ddiv.compare import classify  # noqa: E402

BIG = 9007199254740993  # 2**53 + 1, not representable as a double
D, T = dt.date, dt.datetime
UTC = dt.timezone.utc
ERR = "DivisionByZero: division by zero"

# (name, ref_rows, ref_err, got_rows, got_err, expected lenient, expected strict)
CASES = [
    # values that differ must be reported
    ("integer 100 vs 101", [[100]], None, [[101]], None, "silent_value", "silent_value"),
    ("NULL vs 0", [[None]], None, [[0]], None, "silent_value", "silent_value"),
    ("0 vs NULL", [[0]], None, [[None]], None, "silent_value", "silent_value"),
    ("empty string vs NULL", [[""]], None, [[None]], None, "silent_value", "silent_value"),
    ("text case differs", [["abc"]], None, [["ABC"]], None, "silent_value", "silent_value"),
    ("trailing space differs", [["abc "]], None, [["abc"]], None, "silent_value", "silent_value"),
    ("timestamp vs date, time lost", [[T(2024, 1, 31, 10, 30)]], None, [[D(2024, 1, 31)]], None,
     "silent_value", "silent_value"),
    ("date one day off", [[D(2024, 2, 29)]], None, [[D(2024, 3, 1)]], None, "silent_value", "silent_value"),
    ("decimal 2.5 vs 3", [[Decimal("2.5")]], None, [[3]], None, "silent_value", "silent_value"),
    ("double differs at 1e-9", [[1.0]], None, [[1.000000001]], None, "silent_value", "silent_value"),
    ("NaN vs 0", [[float("nan")]], None, [[0.0]], None, "silent_value", "silent_value"),
    ("+inf vs -inf", [[float("inf")]], None, [[float("-inf")]], None, "silent_value", "silent_value"),
    ("missing duplicate row", [[1], [1]], None, [[1]], None, "silent_rows", "silent_rows"),
    ("extra row", [[1]], None, [[1], [2]], None, "silent_rows", "silent_rows"),
    ("extra column", [[1]], None, [[1, 2]], None, "silent_rows", "silent_rows"),
    ("rows in other order", [[1], [2]], None, [[2], [1]], None, "silent_value", "silent_value"),
    ("ISO date vs ISO midnight, both text", [["2024-01-31"]], None,
     [["2024-01-31 00:00:00"]], None, "silent_value", "silent_value"),
    # precision loss: hidden by the lenient tolerance, caught by the strict mode
    ("2**53+1 vs rounded double", [[BIG]], None, [[float(BIG)]], None, "type_only", "silent_value"),
    ("decimal 2**53+1 vs rounded double", [[Decimal(BIG)]], None, [[float(BIG)]], None,
     "type_only", "silent_value"),
    ("decimal 0.01 vs 0.010000000000000002", [[Decimal("0.01")]], None, [[0.010000000000000002]], None,
     "type_only", "silent_value"),
    ("double last-digit difference", [[0.1 + 0.2]], None, [[0.3]], None, "agree", "silent_value"),
    # same value in another representation: type-only in both modes
    ("boolean true vs integer 1", [[True]], None, [[1]], None, "type_only", "type_only"),
    ("date vs midnight timestamp", [[D(2024, 1, 31)]], None, [[T(2024, 1, 31)]], None, "type_only", "type_only"),
    ("date vs ISO text", [[D(2024, 1, 31)]], None, [["2024-01-31"]], None, "type_only", "type_only"),
    ("UTC timestamp vs naive", [[T(2024, 1, 1, tzinfo=UTC)]], None, [[T(2024, 1, 1)]], None, "agree", "agree"),
    ("integer 2 vs double 2.0", [[2]], None, [[2.0]], None, "type_only", "type_only"),
    ("decimal 0.1 vs double 0.1", [[Decimal("0.1")]], None, [[0.1]], None, "type_only", "type_only"),
    ("2**53 vs double 2**53", [[2 ** 53]], None, [[float(2 ** 53)]], None, "type_only", "type_only"),
    # identical results
    ("identical rows", [[1, "a", None]], None, [[1, "a", None]], None, "agree", "agree"),
    ("NaN vs NaN", [[float("nan")]], None, [[float("nan")]], None, "agree", "agree"),
    ("signed zero", [[0.0]], None, [[-0.0]], None, "agree", "agree"),
    ("empty result", [], None, [], None, "agree", "agree"),
    # errors
    ("source error, target result", None, ERR, [[1]], None, "masked_error", "masked_error"),
    ("both raise", None, ERR, None, "Exception: Divide by zero error", "agree_error", "agree_error"),
    ("target raises", [[1]], None, None, "Exception: boom", "target_error", "target_error"),
]


def main():
    failed = 0
    for name, rr, re_, gr, ge, want_l, want_s in CASES:
        got_l = classify(rr, re_, gr, ge)[0]
        got_s = classify(rr, re_, gr, ge, strict=True)[0]
        ok = got_l == want_l and got_s == want_s
        failed += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {name}: lenient {got_l}, strict {got_s}")
    print(f"{len(CASES) - failed} of {len(CASES)} controls as expected")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
