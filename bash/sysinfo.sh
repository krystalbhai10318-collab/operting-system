#!/usr/bin/env bash
# Live host statistics from /proc and df (Linux). Used by OSim menu option 6.
set -euo pipefail
echo "== OSim host information =="
echo "Date        : $(date '+%Y-%m-%d %H:%M:%S')"
echo "Kernel      : $(uname -sr)"
if [[ -r /proc/loadavg ]]; then
  read -r l1 l5 l15 _ < /proc/loadavg
  echo "Load average: $l1 (1m)  $l5 (5m)  $l15 (15m)"
fi
echo "CPU cores   : $(grep -c '^processor' /proc/cpuinfo 2>/dev/null || echo n/a)"
if [[ -r /proc/meminfo ]]; then
  total=$(awk '/^MemTotal:/ {print $2}' /proc/meminfo)
  avail=$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo)
  used=$(( total - avail ))
  echo "Memory (MB) : total $(( total/1024 ))  used $(( used/1024 ))  available $(( avail/1024 ))  ($(( used*100/total ))% used)"
fi
echo "Disk (/)    : $(df -h / | awk 'NR==2 {print "size "$2"  used "$3"  free "$4"  ("$5" used)"}')"
echo "Processes   : $(ls -d /proc/[0-9]* 2>/dev/null | wc -l) running"
