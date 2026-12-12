#!/usr/bin/env bash
# Build the Zenodo packages from the run outputs and the committed code.
#   data: main run, release study, figures, tables, code snapshot, manifest with SHA-256
#   code: git archive of HEAD
# Usage: bash scripts/package_zenodo.sh [version]   (default 1.1)
set -e
cd "$(dirname "$0")/.."
V=${1:-1.1}
PY=.venv/Scripts/python
OUT=artifacts/zenodo/dialect-divergence-data-v$V
rm -rf "$OUT" && mkdir -p "$OUT"
cp -r artifacts/runs/day1 "$OUT/main_run"
cp -r artifacts/runs/versions "$OUT/release_study"
cp -r artifacts/figures "$OUT/figures"
cp -r paper/generated "$OUT/paper_tables"
git archive --format=zip -o "$OUT/code_snapshot.zip" HEAD
cp scripts/ZENODO_README.md "$OUT/README.md"
( cd "$OUT" && find . -type f ! -name MANIFEST.sha256 | sort | xargs sha256sum > MANIFEST.sha256 )
( cd artifacts/zenodo && rm -f "dialect-divergence-data-v$V.zip" && ../../$PY -c "import shutil; shutil.make_archive('dialect-divergence-data-v$V','zip','.','dialect-divergence-data-v$V')" )
git archive --format=zip --prefix="dialect-divergence-v$V/" -o "artifacts/zenodo/dialect-divergence-code-v$V.zip" HEAD
ls -l artifacts/zenodo; wc -l "$OUT/MANIFEST.sha256"
