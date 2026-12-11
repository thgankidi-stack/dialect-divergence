"""Split the both-error outcome into same-class and different-class errors.

PostgreSQL errors are classed by their SQLSTATE condition (the psycopg exception name); target
errors by keywords in their message. A pair is "same class" when both errors fall in the same
class, for example division by zero in PostgreSQL and "Divide by zero error" in DataFusion. A
target error that names no class (an unknown function, a failed optimizer rule) or names a
different one is "different class".
Usage: python -m ddiv.errclass <results.jsonl> [out.json]
"""
import collections
import json
import re
import sys

PG = {
    "DivisionByZero": "division_by_zero",
    "NumericValueOutOfRange": "out_of_range",
    "InvalidTextRepresentation": "invalid_input",
    "DatetimeFieldOverflow": "datetime_range",
    "InvalidArgumentForPowerFunction": "invalid_argument",
    "SubstringError": "invalid_argument",
    "InvalidArgumentForLogarithm": "invalid_argument",
}

TARGET = [  # checked in order; the first match decides
    ("other", r"no such function|optimizer rule|not implemented|unsupported"),
    ("division_by_zero", r"division by zero|divide by zero"),
    ("datetime_range", r"date out of range|date field value out of range|day value .* out of|unable to parse date"),
    ("invalid_input", r"could not convert string|invalid input syntax"),
    ("out_of_range", r"out of range|overflow"),
    ("invalid_argument", r"square root of a negative|zero raised to a negative|negative (count|substring)|logarithm of"),
]


def pg_class(msg):
    return PG.get((msg or "").split(":", 1)[0], "other")


def target_class(msg):
    m = (msg or "").lower()
    for cls, pat in TARGET:
        if re.search(pat, m):
            return cls
    return "other"


def main(path, out=None):
    recs = [json.loads(l) for l in open(path, encoding="utf-8")]
    counts = collections.defaultdict(collections.Counter)
    cases = []
    for r in recs:
        if r["outcome"] != "agree_error":
            continue
        a = pg_class(r["ref_error"])
        b = pg_class(r["target_error"]) if r["target"].startswith("pg_") else target_class(r["target_error"])
        same = a == b and a != "other"
        counts[r["target"]]["same_class" if same else "different_class"] += 1
        if not same:
            cases.append({"target": r["target"], "qid": r["qid"], "feature": r["feature"], "pg": a,
                          "target_class": b, "target_error": r["target_error"]})
    summary = {"per_target": {t: dict(c) for t, c in sorted(counts.items())}, "different_class": cases}
    if out:
        json.dump(summary, open(out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(json.dumps(summary["per_target"], indent=1))
    for c in cases:
        print(c["target"], c["qid"], c["feature"], c["pg"], "->", c["target_class"])


if __name__ == "__main__":
    main(*sys.argv[1:3])
