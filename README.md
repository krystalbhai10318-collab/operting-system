# OSim - Integrated OS Resource-Management Simulator (CSE103 Capstone)

One Python application that simulates the four resources an operating system must share:
**CPU time, memory, deadlock-prone resources and disk bandwidth**. Everything runs from one menu and one
JSON dataset; Bash scripts supply live host statistics and log summaries.

## Requirements
- Python 3.9+ and `matplotlib` (charts only) - `pip install -r requirements.txt`
- Bash (Linux, macOS, WSL, or Git Bash on Windows) for `bash/*.sh` and menu options 6-7

## Open in VS Code
1. `File > Open Folder...` and choose `OSim`.
2. Install the recommended extensions (Python, Debugpy).
3. Open a terminal (``Ctrl+` ``) and run:
   ```bash
   python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```
4. Press **F5** and choose a launch configuration: *interactive menu*, *automatic full run*, or *unit tests*.
   Or use **Terminal > Run Task...**.

## Run from the command line
| Command | What it does |
|---|---|
| `python main.py` | interactive menu (options 1-9) |
| `python main.py --auto` | run every module, write tables/charts/traces to `outputs/` (exit 0; bad dataset = exit 2) |
| `python main.py --data other.json` | use a different dataset |
| `python -m unittest discover -s tests -v` | 89 automated tests |
| `bash bash/run_all.sh` | tests + auto run + Bash helpers + log summary (reproduces all evidence) |

## Project layout
```
OSim/
  main.py                 menu + --auto mode
  osrm/
    scheduler.py          FCFS, SJF, SRTF, Round Robin, Priority
    memory.py             FIFO / LRU / OPT paging; first/best/worst-fit partitions
    deadlock.py           Banker's safety, resource request, detection
    storage.py            FCFS, SSTF, SCAN, C-SCAN, LOOK, C-LOOK
    validators.py         every input rule (ValidationError)
    reporting.py          tables, Gantt, CSV, charts, logger
    bash_bridge.py        Python -> Bash (subprocess, timeout, BashError)
    analysis.py           comparisons across datasets; writes outputs/
  bash/  sysinfo.sh  log_summary.sh  run_all.sh
  data/sample_input.json  datasets A, B, C (D is 30 seeded random workloads), paging, Banker, disk
  tests/test_osrm.py      valid / invalid / boundary / integration tests
  outputs/                charts, tables (CSV), traces, captures
  logs/activity.log       every action, warning and error
```

## Design rules
- Every algorithm is a function returning a **plain dictionary**, so menu, CSV, charts and tests share one format.
- All input goes through `validators.py`; the menu re-prompts on `ValidationError` and a last-resort guard keeps it alive.
- Assumptions: integer time units, zero context-switch cost, lower priority number = higher priority,
  fixed partitions, C-SCAN/C-LOOK count the return jump, results are simulations not kernel measurements.
