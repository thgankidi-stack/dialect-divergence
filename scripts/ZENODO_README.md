# Data for "When translated SQL runs but answers differently"

Differential study of SQL dialect translation with sqlglot. PostgreSQL 18.7 is the reference;
targets are DuckDB 2.0.1 and SQLite 3.50.4 (translated) and Apache DataFusion 55.0.0 (untranslated).

## Contents

- `main_run/` — main run (sqlglot 30.39.0, 576 queries, 7 targets)
  - `queries.jsonl` — one generated PostgreSQL query per line (`qid`, `family`, `feature`, `shape`, `sql`)
  - `results.jsonl` — one line per (query, target): PostgreSQL and translated SQL, sqlglot warnings,
    errors, up to 12 result rows from each side, the outcome class and the first differing value
  - `environment.json` — engine and translator versions, platform, code commit, timing
  - `summary.json` — outcome counts per target, silent divergences per family and per root cause,
    warning analysis
- `release_study/<version>/` — the same queries under nine sqlglot releases (20.0.0 to 30.39.0);
  `versions_summary.json` has silent and loud counts per release and target
- `figures/` — Fig1 (causes), Fig2 (releases)
- `paper_tables/` — LaTeX tables and number macros generated from the files above
- `code_snapshot.zip` — the harness at the commit that produced the tables
- `MANIFEST.sha256` — SHA-256 of every file

## Outcome classes

agree, type_only (same values, different type class), silent_value (different values or rows,
no error), masked_error (PostgreSQL errors, target returns a result), target_error, agree_error
(both error), translate_error. Silent = silent_value + masked_error (+ silent_rows);
loud = target_error + translate_error.

## Reproducing

See `README.md` inside `code_snapshot.zip`. A run needs PostgreSQL 18 with the built-in C.UTF-8
locale provider and the pinned Python packages in `requirements.txt`; it takes about 10 seconds.

## Licence

Data: CC BY 4.0. Code: see the licence file in the code snapshot.
