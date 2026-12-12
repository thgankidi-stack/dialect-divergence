"""Summaries of a run: outcome counts per target, silent divergences per family, and whether
sqlglot's warnings flag the queries that diverge silently.
Usage: python -m ddiv.analyze <run_dir>   (writes summary.json and prints tables)
"""
import json
import os
import sys
from collections import Counter, defaultdict

from . import labels as L

OUTCOMES = ["agree", "type_only", "silent_value", "silent_rows", "masked_error", "agree_error",
            "target_error", "translate_error"]
SILENT = {"silent_value", "silent_rows", "masked_error"}
LOUD = {"target_error", "translate_error"}


def main(run_dir):
    rows = [json.loads(l) for l in open(os.path.join(run_dir, "results.jsonl"), encoding="utf-8")]
    targets = list(dict.fromkeys(r["target"] for r in rows))
    families = list(dict.fromkeys(r["family"] for r in rows))
    out = {"outcomes": {}, "silent_by_family": {}, "warnings": {}, "silent_features": {}}

    print("Outcomes per target (queries)")
    print("target".ljust(20) + "".join(o[:10].rjust(11) for o in OUTCOMES) + "  silent%".rjust(9))
    for t in targets:
        c = Counter(r["outcome"] for r in rows if r["target"] == t)
        n = sum(c.values())
        s = sum(c[o] for o in SILENT)
        out["outcomes"][t] = {**{o: c.get(o, 0) for o in OUTCOMES}, "total": n, "silent": s,
                              "loud": sum(c[o] for o in LOUD)}
        print(t.ljust(20) + "".join(str(c.get(o, 0)).rjust(11) for o in OUTCOMES) + f"{100 * s / n:8.1f}%")

    print("\nSilent divergences per family (queries)")
    print("family".ljust(12) + "".join(t[:13].rjust(14) for t in targets) + "   n")
    for f in families:
        sub = [r for r in rows if r["family"] == f]
        n = len(sub) // len(targets)
        cnt = {t: sum(1 for r in sub if r["target"] == t and r["outcome"] in SILENT) for t in targets}
        out["silent_by_family"][f] = {"n": n, **cnt}
        print(f.ljust(12) + "".join(str(cnt[t]).rjust(14) for t in targets) + f"{n:5d}")

    print("\nDo sqlglot warnings flag silent divergences? (translated targets only)")
    for t in targets:
        if t == "datafusion" or t.endswith("+raw"):  # receives the PostgreSQL text unchanged; nothing to warn about
            continue
        sub = [r for r in rows if r["target"] == t and r.get("sql_target") is not None]
        silent = [r for r in sub if r["outcome"] in SILENT]
        warned = [r for r in sub if r.get("warnings")]
        tp = sum(1 for r in silent if r.get("warnings"))
        out["warnings"][t] = {"translated": len(sub), "warned": len(warned), "silent": len(silent),
                              "silent_warned": tp}
        print(f"  {t:20} translated={len(sub):4} warned={len(warned):4} silent={len(silent):4} silent&warned={tp:3}")

    # The curated cause labels apply to the study configurations, not the raw baselines.
    cause_targets = [t for t in targets if not t.endswith("+raw")]
    print("\nSilent divergences per root cause (queries)")
    print("cause".ljust(20) + "".join(t[:13].rjust(14) for t in cause_targets))
    out["silent_by_cause"] = {}
    for c in L.CAUSES + ["unlabelled"]:
        cnt = {t: sum(1 for r in rows if r["target"] == t and r["outcome"] in SILENT
                      and L.cause(r["family"], r["feature"], t, r["outcome"]) == c) for t in cause_targets}
        if c == "unlabelled" and not any(cnt.values()):
            continue
        out["silent_by_cause"][c] = cnt
        print(c.ljust(20) + "".join(str(cnt[t]).rjust(14) for t in cause_targets))

    feats = defaultdict(lambda: Counter())
    for r in rows:
        if r["outcome"] in SILENT:
            feats[r["target"]][f'{r["family"]}/{r["feature"]}'] += 1
    out["silent_features"] = {t: dict(c.most_common()) for t, c in feats.items()}
    json.dump(out, open(os.path.join(run_dir, "summary.json"), "w"), indent=2)


if __name__ == "__main__":
    main(sys.argv[1])
