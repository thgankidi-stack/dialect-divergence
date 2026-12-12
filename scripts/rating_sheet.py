"""Blind second-rater sheet for the root-cause labels, and its scoring.

  python scripts/rating_sheet.py make             writes rating/sheet.csv
  python scripts/rating_sheet.py score <filled>   agreement and Cohen's kappa against ddiv/labels.py

One item per (feature, target engine) with a silent value difference. Masked errors are left out:
they are labelled error_handling by rule, so rating them would inflate the agreement. The sheet
carries no labels; `score` rebuilds the same items and looks the labels up.
"""
import collections
import csv
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from ddiv import labels as L  # noqa: E402

RESULTS = ROOT / "artifacts" / "runs" / "day1" / "results.jsonl"
SHEET = ROOT / "rating" / "sheet.csv"
CHOICES = [c for c in L.CAUSES if c != "error_handling"]
NAMES = {"duckdb": "DuckDB", "sqlite": "SQLite", "datafusion": "DataFusion"}
EXAMPLES = 3


def items():
    """[(item_id, label, records)], in a fixed shuffled order. Plain-mode records come first."""
    groups = collections.defaultdict(list)
    with open(RESULTS, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            base = r["target"].split("+")[0]
            if base in NAMES and r["outcome"] in ("silent_value", "silent_rows"):
                if r["family"] != "error":
                    groups[(r["feature"], base)].append(r)
    out = []
    for (feature, base), recs in sorted(groups.items()):
        recs.sort(key=lambda r: ("+" in r["target"], r["qid"]))
        r = recs[0]
        out.append((L.cause(r["family"], feature, base, r["outcome"]), recs))
    bad = [(lab, recs[0]["feature"]) for lab, recs in out if lab not in CHOICES]
    if bad:
        sys.exit(f"items with a label outside the choices: {bad}")
    random.Random(2026).shuffle(out)
    return [(f"R{n:03d}", lab, recs) for n, (lab, recs) in enumerate(out, 1)]


def difference(r):
    ref, got = r["ref_rows"], r["got_rows"]
    if len(ref) != len(got):
        return f"PostgreSQL returns {len(ref)} rows {ref[:5]}; target returns {len(got)} rows {got[:5]}"
    d = r["detail"]["first"]
    row = ref[d["row"]]
    where = f"row id {row[0]}" if len(row) > 1 else f"result row {d['row'] + 1}"
    return f"{where}: PostgreSQL {d['ref']}  |  target {d['got']}"


def make():
    SHEET.parent.mkdir(exist_ok=True)
    head = ["item", "target_engine"]
    for n in range(1, EXAMPLES + 1):
        head += [f"postgresql_query_{n}", f"query_run_on_target_{n}", f"first_difference_{n}"]
    head += ["divergent_queries", "cause", "note"]
    all_items = items()
    with open(SHEET, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(head)
        for item, _, recs in all_items:
            plain = [r for r in recs if "+" not in r["target"]] or recs
            row = [item, NAMES[plain[0]["target"].split("+")[0]]]
            for r in (plain + [None] * EXAMPLES)[:EXAMPLES]:
                row += [r["sql_pg"], r["sql_target"], difference(r)] if r else ["", "", ""]
            row += [len(plain), "", ""]
            w.writerow(row)
    print(f"{len(all_items)} items -> {SHEET}")


def kappa(pairs):
    n = len(pairs)
    po = sum(a == b for a, b in pairs) / n
    ca, cb = collections.Counter(a for a, _ in pairs), collections.Counter(b for _, b in pairs)
    pe = sum(ca[c] * cb[c] for c in CHOICES) / n**2
    return po, (po - pe) / (1 - pe) if pe < 1 else float("nan")


def score(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rated = {r["item"]: r for r in csv.DictReader(f)}
    pairs, differ, problems = [], [], []
    for item, lab, recs in items():
        got = rated.get(item, {}).get("cause", "").strip().lower().replace(" ", "_")
        if got not in CHOICES:
            problems.append(f"{item}: {got!r}")
            continue
        pairs.append((lab, got))
        if got != lab:
            differ.append((item, recs[0]["feature"], recs[0]["target"], lab, got, rated[item]["note"]))
    if problems:
        sys.exit("missing or unknown cause (use one of " + ", ".join(CHOICES) + "):\n" + "\n".join(problems))
    po, k = kappa(pairs)
    print(f"items {len(pairs)}  agreement {po:.1%}  Cohen's kappa {k:.2f}")
    for d in differ:
        print("  {}  {} on {}: study={}  rater={}  {}".format(*d))


if __name__ == "__main__":
    if sys.argv[1:] == ["make"]:
        make()
    elif len(sys.argv) == 3 and sys.argv[1] == "score":
        score(sys.argv[2])
    else:
        sys.exit(__doc__)
