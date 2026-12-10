#!/usr/bin/env bash
# Regenerate tables/figures from the run outputs and compile main.pdf with Tectonic.
set -e
cd "$(dirname "$0")"
ROOT=..
( cd $ROOT/src && ../.venv/Scripts/python -m ddiv.tables ../artifacts/runs/day1 ../artifacts/runs/versions ../paper/generated \
  && ../.venv/Scripts/python -m ddiv.figures ../artifacts/runs/day1 ../artifacts/runs/versions ../paper/figures )
../.venv/Scripts/python springer_refs.py
mkdir -p build && cp -r main.tex refs.bib generated figures build/
cd build
${TECTONIC:-/c/Users/thgan/Downloads/adaptive-qo-paper/tools/tectonic/tectonic.exe} -X compile main.tex 2>&1 | grep -v Fontconfig | grep -iE "error|undefined|overfull|multiply" || true
ls -l main.pdf
