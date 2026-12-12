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
- `tests/test_compare.py` 34 positive and negative controls for the comparator (`python tests/test_compare.py`)

Raw results and logs are not kept in git; they are archived separately (see the paper's data
availability statement).

## Run
```
pip install -r requirements.txt
# PostgreSQL 18 with the builtin C.UTF-8 locale, reachable at DDIV_PG_DSN
cd src
python -m ddiv.generator ../artifacts/queries.jsonl
python -m ddiv.run ../artifacts/queries.jsonl ../artifacts/run
python -m ddiv.recheck ../artifacts/run/results.jsonl ../artifacts/run/strict_recheck.json
python -m ddiv.errclass ../artifacts/run/results.jsonl ../artifacts/run/error_classes.json
```

## Licence

Code: MIT (see `LICENSE`). Data on Zenodo: CC BY 4.0.

Data (version 1.1): https://doi.org/10.5281/zenodo.25112232 (version 1.0: https://doi.org/10.5281/zenodo.25066348)
Code (version 1.1): https://doi.org/10.5281/zenodo.25112202 (version 1.0: https://doi.org/10.5281/zenodo.25066632)
