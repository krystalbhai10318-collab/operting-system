#!/usr/bin/env bash
# Summarise logs/activity.log with grep/awk. Usage: log_summary.sh <logfile>
set -euo pipefail
LOG="${1:-logs/activity.log}"
[[ -f "$LOG" ]] || { echo "log file not found: $LOG" >&2; exit 1; }
echo "== Activity log summary: $LOG =="
echo "Total entries : $(wc -l < "$LOG")"
for lvl in INFO WARNING ERROR; do
  echo "$lvl entries : $(grep -c "| $lvl" "$LOG" || true)"
done
echo "-- actions by module (top 10) --"
awk -F'|' '{ split($3, a, ":"); gsub(/^ +| +$/, "", a[1]); c[a[1]]++ } END { for (k in c) printf "%5d  %s\n", c[k], k }' "$LOG" | sort -rn | head -10
echo "-- last 3 errors/warnings --"
grep -E "\| (WARNING|ERROR)" "$LOG" | tail -3 || echo "(none)"
