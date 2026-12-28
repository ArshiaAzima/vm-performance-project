#!/usr/bin/env bash
set -euo pipefail
if [ "$#" -lt 3 ]; then
    echo "Usage: $0 <label> <threads> <matrix_size> [runs=1] [csv_file] [--drop-caches]"
    exit 1
fi
LABEL="$1"
THREADS="$2"
SIZE="$3"
RUNS="${4:-1}"
CSV_FILE="${5:-}"
EXTRA="${6:-}"

CMD=(python3 scripts/benchmark.py cpu --label "$LABEL" --threads "$THREADS" --size "$SIZE" --runs "$RUNS")
if [ -n "$CSV_FILE" ] && [ "$CSV_FILE" != "-" ] && [ "$CSV_FILE" != "--drop-caches" ]; then
    CMD+=(--csv "$CSV_FILE")
fi
if [ "$EXTRA" = "--drop-caches" ] || [ "$CSV_FILE" = "--drop-caches" ]; then
    CMD+=(--drop-caches)
fi
"${CMD[@]}"
