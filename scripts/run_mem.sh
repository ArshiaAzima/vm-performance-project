#!/usr/bin/env bash
set -euo pipefail
if [ "$#" -lt 4 ]; then
    echo "Usage: $0 <label> <size_mb> <seq|strided> <passes> [runs=1] [csv_file] [--drop-caches]"
    exit 1
fi
LABEL="$1"
SIZE_MB="$2"
PATTERN="$3"
PASSES="$4"
RUNS="${5:-1}"
CSV_FILE="${6:-}"
EXTRA="${7:-}"

CMD=(python3 scripts/benchmark.py mem --label "$LABEL" --size-mb "$SIZE_MB" --pattern "$PATTERN" --passes "$PASSES" --runs "$RUNS")
if [ -n "$CSV_FILE" ] && [ "$CSV_FILE" != "-" ] && [ "$CSV_FILE" != "--drop-caches" ]; then
    CMD+=(--csv "$CSV_FILE")
fi
if [ "$EXTRA" = "--drop-caches" ] || [ "$CSV_FILE" = "--drop-caches" ]; then
    CMD+=(--drop-caches)
fi
"${CMD[@]}"
