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

The main experiment's raw results and logs are archived on Zenodo. Git tracks the
supplemental TPC-H outcomes and SQL.

## Reproducing the experiments

The reported environment used Python 3.14.5 with SQLite 3.50.4 and PostgreSQL 18.7
with the built-in `C.UTF-8` locale provider. SQLite comes from Python's `sqlite3`
module, so its version depends on the Python build. `requirements.txt` pins the
packages for DuckDB, DataFusion, sqlglot and the rest of the Python stack.

Run the following Bash commands from the repository root. On Windows use Git Bash.

1. Create and activate the environment, install dependencies, and check the runtime.
   ```bash
   python -m venv .venv
   source .venv/bin/activate      # Linux or macOS
   # On Windows Git Bash use: source .venv/Scripts/activate
   python -m pip install -r requirements.txt
   python -c "import sys, sqlite3; print(sys.version.split()[0], sqlite3.sqlite_version)"
   export PYTHONPATH=src
   ```
2. Start the PostgreSQL reference.
   ```bash
   mkdir -p tools
   initdb -D tools/pgdata -U postgres --locale-provider=builtin --builtin-locale=C.UTF-8 -E UTF8
   pg_ctl -D tools/pgdata -l tools/pgdata/server.log -o "-p 55432" start
   export DDIV_PG_DSN="host=localhost port=55432 user=postgres dbname=postgres"
   ```
3. Generate and run the 576 edge-case queries across the nine engine/mode configurations.
   The two unchanged-SQL baselines are identified by `+raw`.
   ```bash
   mkdir -p artifacts/runs/day1
   python -m ddiv.generator artifacts/runs/day1/queries.jsonl
   python -m ddiv.run artifacts/runs/day1/queries.jsonl artifacts/runs/day1
   python -m ddiv.analyze artifacts/runs/day1
   python -m ddiv.recheck artifacts/runs/day1/results.jsonl artifacts/runs/day1/strict_recheck.json
   python -m ddiv.errclass artifacts/runs/day1/results.jsonl artifacts/runs/day1/error_classes.json
   ```
4. Install the eight older sqlglot versions in separate directories and run the release study.
   The script uses the activated Python environment by default and also runs the installed
   release.
   ```bash
   for v in 20.0.0 23.0.0 25.0.0 26.0.0 27.0.0 28.0.0 29.0.0 30.0.0; do
     python -m pip install --no-deps --target "tools/sqlglot/$v" "sqlglot==$v"
   done
   bash scripts/run_versions.sh
   ```
5. Regenerate the tables, figures, and PDF. Set `TECTONIC` to the executable path
   if it is absent from PATH.
   ```bash
   bash pvldb/build.sh
   ```
6. Run the comparator controls. The expected final line is `35 of 35 controls as expected`.
   ```bash
   python tests/test_compare.py
   ```

### Replay the archived results without PostgreSQL

Download and extract the Zenodo v1.2.0 data package. Verify its contents against
`MANIFEST.sha256` from inside the extracted directory. Copy `main_run/` and
`release_study/` into `artifacts/runs/day1/` and `artifacts/runs/versions/`,
respectively, keeping `queries.jsonl` directly inside `day1/`. Then run the
three analysis commands from step 3, the table/figure build from step 5, and
the comparator controls from step 6. These steps use the archived results and
do not execute queries against PostgreSQL.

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

With the PostgreSQL reference running, run from the repository root:

    python -m ddiv.tpch_check pvldb/supplement/tpch-results.json /absolute/path/to/extensions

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
