#!/usr/bin/env bash
# Build the PVLDB version. Tables, numbers and figures come from the same generators as the journal version.
set -e
cd "$(dirname "$0")"
( cd ../src && ../.venv/Scripts/python -m ddiv.tables ../artifacts/runs/day1 ../artifacts/runs/versions ../paper/generated >/dev/null \
  && ../.venv/Scripts/python -m ddiv.figures ../artifacts/runs/day1 ../artifacts/runs/versions ../paper/figures >/dev/null )
mkdir -p build && rm -rf build/generated build/figures
cp main.tex refs.bib acmart.cls pvldb.sty ACM-Reference-Format.bst build/ && cp -r ../paper/generated ../paper/figures build/
cd build
${TECTONIC:-/c/Users/thgan/Downloads/adaptive-qo-paper/tools/tectonic/tectonic.exe} -X compile --keep-intermediates main.tex 2>&1 | grep -v Fontconfig | grep -iE "error|undefined|overfull" || true
ls -l main.pdf
