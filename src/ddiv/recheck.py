"""Re-compare stored results with the lenient and the strict comparison.

Reads a results.jsonl written by run.py, rebuilds the stored values (decimals, dates and
timestamps are stored as their Python repr), and recomputes the outcome of every pair in which
both engines returned rows. The lenient recomputation must reproduce the stored outcome; the
strict recomputation shows which pairs a tolerance-free numeric comparison would change.
Usage: python -m ddiv.recheck <results.jsonl> [out.json]
"""
import collections
import datetime as dt
import json
import re
import sys
from decimal import Decimal

from . import compare as C

_DEC = re.compile(r"^Decimal\('([^']*)'\)$")
_DT = re.compile(r"^datetime\.(datetime|date)\(([\d, ]+?)(, tzinfo=datetime\.timezone\.utc)?\)$")


def rebuild(v):
    if isinstance(v, list):
        return [rebuild(x) for x in v]
    if not isinstance(v, str):
        return v
    m = _DEC.match(v)
    if m:
        return Decimal(m.group(1))
    m = _DT.match(v)
    if m:
        parts = [int(x) for x in m.group(2).split(",")]
        if m.group(1) == "date":
            return dt.date(*parts)
        return dt.datetime(*parts, tzinfo=dt.timezone.utc if m.group(3) else None)
    return v


def main(path, out=None):
    recs = [json.loads(l) for l in open(path, encoding="utf-8")]
    mismatch_lenient = 0
    changed = collections.defaultdict(list)
    for r in recs:
        if r["outcome"] not in ("agree", "type_only", "silent_value", "silent_rows"):
            continue
        ref, got = rebuild(r["ref_rows"]), rebuild(r["got_rows"])
        lenient = C.compare(ref, got)[0]
        strict, det = C.compare(ref, got, strict=True)
        if lenient != r["outcome"]:
            mismatch_lenient += 1
        if strict != lenient:
            changed[r["target"]].append({"qid": r["qid"], "feature": r["feature"], "lenient": lenient,
                                         "strict": strict, "first": det.get("first")})
    summary = {"pairs_rechecked": sum(r["outcome"] in ("agree", "type_only", "silent_value", "silent_rows")
                                      for r in recs),
               "lenient_differs_from_stored": mismatch_lenient,
               "strict_changes_per_target": {t: len(v) for t, v in sorted(changed.items())},
               "strict_changes": dict(sorted(changed.items()))}
    text = json.dumps(summary, indent=1, ensure_ascii=False)
    if out:
        open(out, "w", encoding="utf-8").write(text + "\n")
    print(json.dumps({k: v for k, v in summary.items() if k != "strict_changes"}, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:3])
