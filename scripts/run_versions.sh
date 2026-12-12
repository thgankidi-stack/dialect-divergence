#!/usr/bin/env bash
# Run the same query set under several sqlglot releases (translated targets only).
# Each release is installed with: pip install --no-deps --target tools/sqlglot/<v> sqlglot==<v>
set -e
cd "$(dirname "$0")/../src"
Q=${1:-../artifacts/runs/day1/queries.jsonl}
OUT=${2:-../artifacts/runs/versions}
PYTHON="${PYTHON:-${PY:-python}}"
for v in 20.0.0 23.0.0 25.0.0 26.0.0 27.0.0 28.0.0 29.0.0 30.0.0; do
  PYTHONPATH="../tools/sqlglot/$v" "$PYTHON" -m ddiv.run "$Q" "$OUT/$v" pg_roundtrip duckdb duckdb+schema sqlite sqlite+schema > /dev/null
  echo "$v done"
done
# the installed release (30.39.0, from requirements.txt)
"$PYTHON" -m ddiv.run "$Q" "$OUT/30.39.0" pg_roundtrip duckdb duckdb+schema sqlite sqlite+schema > /dev/null
"$PYTHON" -m ddiv.versions "$OUT"
# strict (tolerance-free) re-comparison of each release's results
for d in "$OUT"/*/; do
  "$PYTHON" -m ddiv.recheck "${d}results.jsonl" "${d}strict_recheck.json" > /dev/null
done
