"""Outcome counts per sqlglot release. Usage: python -m ddiv.versions <versions_dir>"""
import json
import os
import sys
from collections import Counter

SILENT = {"silent_value", "silent_rows", "masked_error"}
LOUD = {"target_error", "translate_error"}


def _key(v):
    return tuple(int(x) for x in v.split("."))


def main(d):
    vers = sorted((v for v in os.listdir(d) if os.path.exists(os.path.join(d, v, "results.jsonl"))), key=_key)
    table = {}
    targets = None
    for v in vers:
        rows = [json.loads(l) for l in open(os.path.join(d, v, "results.jsonl"), encoding="utf-8")]
        targets = targets or list(dict.fromkeys(r["target"] for r in rows))
        table[v] = {}
        for t in targets:
            c = Counter(r["outcome"] for r in rows if r["target"] == t)
            table[v][t] = {"silent": sum(c[o] for o in SILENT), "loud": sum(c[o] for o in LOUD),
                           "agree": c["agree"] + c["type_only"] + c["agree_error"],
                           "translate_error": c["translate_error"], "total": sum(c.values())}
    print("silent / loud per release")
    print("release".ljust(9) + "".join(t.rjust(22) for t in targets))
    for v in vers:
        print(v.ljust(9) + "".join(f'{table[v][t]["silent"]:>12} / {table[v][t]["loud"]:<7}' for t in targets))
    json.dump(table, open(os.path.join(d, "versions_summary.json"), "w"), indent=2)


if __name__ == "__main__":
    main(sys.argv[1])
