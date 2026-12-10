"""Run every query on PostgreSQL (reference) and on each target, and record the outcome.

Outcome per (query, target):
  agree           same values and types
  type_only       same values, different type class (e.g. numeric -> double)
  silent_value    different values, no error                       (silent wrong answer)
  silent_rows     different number of rows or columns, no error   (silent wrong answer)
  masked_error    PostgreSQL raises an error, the target returns a result (silent)
  agree_error     both raise an error
  target_error    PostgreSQL returns a result, the target raises (loud)
  translate_error sqlglot raises while translating (loud)
Usage: python -m ddiv.run <queries.jsonl> <out_dir> [target ...]
"""
import datetime as dt
import json
import os
import platform
import subprocess
import sys
import time

import sqlglot

from . import compare as C
from . import engines as E


def _err(e):
    return f"{type(e).__name__}: {str(e).strip().splitlines()[0][:300]}" if str(e).strip() else type(e).__name__


def _jsonable(rows, limit=12):
    return None if rows is None else json.loads(json.dumps(rows[:limit], default=repr))


DEFAULT_TARGETS = ["pg_roundtrip", "pg_roundtrip+schema", "duckdb", "duckdb+schema", "sqlite",
                   "sqlite+schema", "datafusion"]


def main(qpath, out_dir, targets):
    os.makedirs(out_dir, exist_ok=True)
    queries = [json.loads(l) for l in open(qpath, encoding="utf-8")]
    ref = E.Postgres()
    bases = {E.split_target(t)[0] for t in targets}
    pool = {b: (ref if b == "pg_roundtrip" else E.RUNNERS[b]()) for b in bases}
    runners = {t: pool[E.split_target(t)[0]] for t in targets}

    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                                cwd=os.path.dirname(__file__)).stdout.strip() or None
    except OSError:
        commit = None
    env = {"started_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "python": sys.version.split()[0], "platform": platform.platform(), "code_commit": commit,
           "sqlglot": sqlglot.__version__, "reference": ref.version(),
           "targets": {t: runners[t].version() for t in targets}, "queries": len(queries),
           "query_file": os.path.basename(qpath)}

    out = open(os.path.join(out_dir, "results.jsonl"), "w", encoding="utf-8")
    t0 = time.time()
    for q in queries:
        try:
            ref_rows, ref_err = ref.run(q["sql_pg"]), None
        except Exception as e:
            ref_rows, ref_err = None, _err(e)
        for t in targets:
            rec = {"qid": q["qid"], "family": q["family"], "feature": q["feature"], "target": t,
                   "sql_pg": q["sql_pg"], "ref_error": ref_err, "ref_rows": _jsonable(ref_rows)}
            try:
                sql_t, warns = E.translate(q["sql_pg"], t)
            except Exception as e:
                rec.update(outcome="translate_error", detail=_err(e), sql_target=None, warnings=[])
                out.write(json.dumps(rec, ensure_ascii=False) + "\n")
                continue
            rec.update(sql_target=sql_t, warnings=warns)
            try:
                got, got_err = runners[t].run(sql_t), None
            except Exception as e:
                got, got_err = None, _err(e)
            rec["target_error"], rec["got_rows"] = got_err, _jsonable(got)
            if ref_err and got_err:
                rec["outcome"] = "agree_error"
            elif ref_err:
                rec["outcome"] = "masked_error"
            elif got_err:
                rec["outcome"] = "target_error"
            else:
                rec["outcome"], rec["detail"] = C.compare(ref_rows, got)
            out.write(json.dumps(rec, ensure_ascii=False, default=repr) + "\n")
    out.close()
    env["finished_utc"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    env["seconds"] = round(time.time() - t0, 1)
    json.dump(env, open(os.path.join(out_dir, "environment.json"), "w"), indent=2)
    print(json.dumps(env, indent=2))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3:] or DEFAULT_TARGETS)
