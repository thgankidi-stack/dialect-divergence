#!/usr/bin/env bash
# Build the Zenodo data package from the run outputs: data, code snapshot, manifest with SHA-256.
set -e
cd "$(dirname "$0")/.."
OUT=artifacts/zenodo/dialect-divergence-data
rm -rf "$OUT" && mkdir -p "$OUT"
cp -r artifacts/runs/day1 "$OUT/main_run"
cp -r artifacts/runs/versions "$OUT/release_study"
cp -r artifacts/figures "$OUT/figures"
cp -r paper/generated "$OUT/paper_tables"
git archive --format=zip -o "$OUT/code_snapshot.zip" HEAD
cp scripts/ZENODO_README.md "$OUT/README.md"
( cd "$OUT" && find . -type f ! -name MANIFEST.sha256 | sort | xargs sha256sum > MANIFEST.sha256 )
( cd artifacts/zenodo && rm -f dialect-divergence-data.zip && ../../.venv/Scripts/python -c "import shutil; shutil.make_archive('dialect-divergence-data','zip','.','dialect-divergence-data')" )
ls -l artifacts/zenodo; wc -l "$OUT/MANIFEST.sha256"
