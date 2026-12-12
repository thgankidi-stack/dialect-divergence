#!/usr/bin/env bash
# Regenerate the paper assets and compile with Tectonic.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH="../src${PYTHONPATH:+:$PYTHONPATH}"
"${PYTHON:-python}" -m ddiv.tables ../artifacts/runs/day1 ../artifacts/runs/versions ../paper/generated
"${PYTHON:-python}" -m ddiv.figures ../artifacts/runs/day1 ../artifacts/runs/versions ../paper/figures
mkdir -p build/generated build/figures
cp main.tex refs.bib acmart.cls pvldb.sty ACM-Reference-Format.bst build/
cp ../paper/generated/*.tex build/generated/
cp ../paper/figures/*.pdf build/figures/
cd build
"${TECTONIC:-tectonic}" -X compile --keep-intermediates main.tex
