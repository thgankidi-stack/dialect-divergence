# Dialect divergence

Differential testing of automatic SQL dialect translation. Every query is written in PostgreSQL,
run on PostgreSQL (the reference), translated with sqlglot to each target engine, run there, and the
two results are compared. The outcome records whether the target agrees, returns a different answer
without any error (a silent divergence), or fails loudly.

## Layout
- `src/ddiv/schema.py` test table with edge values, loaded identically into every engine
- `src/ddiv/generator.py` deterministic query generator (feature templates x columns x literals)
- `src/ddiv/engines.py` engine runners and the translation step (plain and schema-aware modes)
- `src/ddiv/compare.py` value and type comparison against the reference
- `src/ddiv/run.py` harness; writes `results.jsonl` and `environment.json`
- `src/ddiv/recheck.py` re-compares stored results in the lenient mode (reproduces the stored outcomes) and in the strict numeric mode; writes `strict_recheck.json`
- `src/ddiv/errclass.py` splits the both-error outcome into same-class and different-class errors; writes `error_classes.json`
- `tests/test_compare.py` 35 positive and negative controls for the comparator (`python tests/test_compare.py`)

Raw results and logs are not kept in git; they are archived separately (see the paper's data
availability statement).

## Reproducing the experiments

Requirements: Python 3.12 or later, and PostgreSQL 18 with the built-in `C.UTF-8` locale provider
(the reference engine). DuckDB, DataFusion, SQLite (through Python's `sqlite3`) and sqlglot are
installed from `requirements.txt` at the pinned versions.

1. Install the Python packages:
   ```
   python -m venv .venv && .venv/Scripts/pip install -r requirements.txt   # bin/ instead of Scripts/ on Linux and macOS
   ```
2. Start a PostgreSQL 18 cluster with the built-in locale and point the harness at it:
   ```
   initdb -D pgdata -U postgres --locale-provider=builtin --builtin-locale=C.UTF-8 -E UTF8
   pg_ctl -D pgdata -o "-p 55432" start
   export DDIV_PG_DSN="host=localhost port=55432 user=postgres dbname=postgres"   # the default
   ```
3. Main run: generate the 576 edge-case queries and run all nine engine/mode configurations.
   DuckDB and SQLite each include an unchanged-SQL baseline (`+raw`) on the same engine.
   ```
   cd src
   python -m ddiv.generator ../artifacts/runs/day1/queries.jsonl
   python -m ddiv.run ../artifacts/runs/day1/queries.jsonl ../artifacts/runs/day1
   python -m ddiv.analyze ../artifacts/runs/day1
   python -m ddiv.recheck ../artifacts/runs/day1/results.jsonl ../artifacts/runs/day1/strict_recheck.json
   python -m ddiv.errclass ../artifacts/runs/day1/results.jsonl ../artifacts/runs/day1/error_classes.json
   ```
4. Release study: install each older sqlglot release into its own folder, then run the script, which
   also runs the installed release and writes `versions_summary.json`.
   ```
   for v in 20.0.0 23.0.0 25.0.0 26.0.0 27.0.0 28.0.0 29.0.0 30.0.0; do
     pip install --no-deps --target tools/sqlglot/$v sqlglot==$v; done
   bash scripts/run_versions.sh
   ```
5. Tables and figures of the paper:
   ```
   cd src
   python -m ddiv.tables ../artifacts/runs/day1 ../artifacts/runs/versions ../paper/generated
   python -m ddiv.figures ../artifacts/runs/day1 ../artifacts/runs/versions ../paper/figures
   bash ../pvldb/build.sh    # set TECTONIC to the Tectonic executable if it is not on PATH
   ```
6. Comparator controls: `python tests/test_compare.py` (from the repository root, with `src` on
   `PYTHONPATH`) should print `35 of 35 controls as expected`.

Without PostgreSQL, steps 5 and 6 and the re-check scripts run on the archived results: download
the data record corresponding to this revision and use its `main_run/` and `release_study/` folders in place of
`artifacts/runs/day1` and `artifacts/runs/versions`. The archived `summary.json` and
`versions_summary.json` should match the ones you produce; the archived `MANIFEST.sha256` lists the
hash of every file.

## Independent TPC-H workload check

The supplement checks all 22 query texts supplied by the DuckDB 2.0.1 TPC-H extension.
The script generates the eight tables at scale factor 0.01, loads the same rows into
temporary PostgreSQL tables and an in-memory SQLite database, and compares full result
row multisets. It records unchanged and plain-translation outcomes separately. For
pairs returning rows, it records both the default comparison and the strict-numeric
comparison without relative tolerance.

Install the official TPC-H extension once into a writable extension directory, using the
same DuckDB Python version as the run:

    python -c "import duckdb; c=duckdb.connect(config={'extension_directory':'/absolute/path/to/extensions'}); c.execute('INSTALL tpch')"

With the PostgreSQL reference running, run from `src/`:

    python -m ddiv.tpch_check ../pvldb/supplement/tpch-results.json /absolute/path/to/extensions

The checked-in supplement records the observed SQL, result classifications and first
differences. The Zenodo v1.2.0 data package is the archive for the main edge-case and
release experiments. To rescore the second rater, run
`python scripts/rating_sheet.py score rating/rater2.csv` from the repository root after
placing the main run files under `artifacts/runs/day1`.

## Licence

Code: MIT (see `LICENSE`). Data on Zenodo: CC BY 4.0.

Data (v1.2.0): https://doi.org/10.5281/zenodo.25132951
Software (v1.2.0): https://doi.org/10.5281/zenodo.25133034

The v1.0.0 snapshots predate the unchanged-SQL baselines:
[data](https://doi.org/10.5281/zenodo.25066348) and
[software](https://doi.org/10.5281/zenodo.25066632).
