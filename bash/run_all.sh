#!/usr/bin/env bash
# Reproduce everything: tests -> automatic run -> bash helpers -> log summary.
set -euo pipefail
cd "$(dirname "$0")/.."
PY="${PYTHON:-python3}"
mkdir -p outputs/traces outputs/charts outputs/tables logs
echo "[1/4] Unit tests";            "$PY" -m unittest discover -s tests -v 2>&1 | tee outputs/traces/test_results.txt | tail -5
echo "[2/4] Automatic full run";    "$PY" main.py --auto
echo "[3/4] Host information";      bash bash/sysinfo.sh | tee outputs/traces/sysinfo.txt
echo "[4/4] Log summary";           bash bash/log_summary.sh logs/activity.log | tee outputs/traces/log_summary.txt
echo "Done. See outputs/ for tables, charts and traces."
