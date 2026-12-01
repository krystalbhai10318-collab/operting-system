#!/usr/bin/env python3
"""OSim - Integrated OS Resource-Management Simulator.

Usage:
    python main.py                 interactive menu
    python main.py --auto          run every module non-interactively (exit 0 = ok, 2 = bad dataset)
    python main.py --data FILE     use another JSON dataset
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from osrm import analysis, deadlock, memory, reporting, scheduler, storage
from osrm.bash_bridge import BashError, log_summary, system_info
from osrm.validators import ValidationError, parse_int_list, validate_frames, validate_processes, validate_quantum

ROOT = Path(__file__).resolve().parent
DEFAULT_DATA = ROOT / "data" / "sample_input.json"
log = reporting.get_logger()

MENU = """
==================== OSim - OS Resource Manager ====================
 1. CPU scheduling        (FCFS, SJF, SRTF, RR, Priority)
 2. Page replacement      (FIFO, LRU, OPT)
 3. Partition allocation  (first / best / worst fit)
 4. Deadlock              (Banker's safety, request, detection)
 5. Disk scheduling       (FCFS, SSTF, SCAN, C-SCAN, LOOK, C-LOOK)
 6. Host system info      (Bash: /proc, df)
 7. Activity-log summary  (Bash: grep/awk)
 8. Full analysis         (tables, charts, traces -> outputs/)
 9. Exit
====================================================================="""


# ---------------------------------------------------------------- input helpers
def ask(prompt: str, parser):
    """Re-prompt until `parser(text)` succeeds. EOF ends the program cleanly."""
    while True:
        try:
            text = input(prompt)
        except EOFError:
            print("\n[input closed - exiting]")
            log.info("main: EOF on stdin")
            sys.exit(0)
        try:
            return parser(text)
        except ValidationError as exc:
            print(f"  ! {exc}")
            log.warning("menu: invalid input - %s", exc)


def parse_single_int(text: str) -> int:
    try:
        return int(text.strip())
    except ValueError:
        raise ValidationError(f"'{text.strip()}' is not an integer") from None


def ask_processes():
    def parser(text):
        n = parse_single_int(text)
        if n < 1:
            raise ValidationError("need at least one process")
        return n
    n = ask("Number of processes: ", parser)
    procs = []
    for i in range(1, n + 1):
        def one(text, i=i):
            nums = parse_int_list(text, "process")
            if len(nums) != 3:
                raise ValidationError("enter: arrival burst priority")
            validate_processes([{"pid": f"P{i}", "arrival": nums[0], "burst": nums[1], "priority": nums[2]}])
            return {"pid": f"P{i}", "arrival": nums[0], "burst": nums[1], "priority": nums[2]}
        procs.append(ask(f"P{i} (arrival burst priority): ", one))
    return procs


# ------------------------------------------------------------------- menu actions
def do_cpu(data):
    print("a) dataset from file   b) manual entry")
    mode = ask("Choice [a/b]: ", lambda t: t.strip().lower() if t.strip().lower() in ("a", "b") else
               (_ for _ in ()).throw(ValidationError("enter a or b")))
    if mode == "a":
        keys = list(data["cpu"]["datasets"])
        key = ask(f"Dataset {keys}: ", lambda t: t.strip().upper() if t.strip().upper() in keys else
                  (_ for _ in ()).throw(ValidationError(f"choose one of {keys}")))
        procs = data["cpu"]["datasets"][key]["processes"]
    else:
        procs = ask_processes()
    q = ask(f"Time quantum for RR [{data['cpu'].get('quantum', 4)}]: ",
            lambda t: validate_quantum(parse_single_int(t)) if t.strip() else data["cpu"].get("quantum", 4))
    results = scheduler.run_all(procs, q)
    for name, r in results.items():
        print(f"\n--- {name} ---\n{reporting.cpu_table(r)}\n{reporting.gantt_text(r['gantt'])}")
    print("\nSummary")
    print(reporting.table(["Algorithm", "Avg wait", "Avg turnaround", "Avg response", "Ctx switches", "CPU util %"],
                          [[n, f"{r['avg_waiting']:.2f}", f"{r['avg_turnaround']:.2f}", f"{r['avg_response']:.2f}",
                            r["context_switches"], f"{r['cpu_utilization']:.1f}"] for n, r in results.items()]))
    log.info("cpu: compared %d processes, q=%d, best wait=%s", len(procs), q,
             min(results, key=lambda n: results[n]["avg_waiting"]))


def do_paging(data):
    refs = ask("Reference string (e.g. 7 0 1 2 0 3): ", lambda t: parse_int_list(t, "reference string"))
    frames = ask("Number of frames (1-64): ", lambda t: validate_frames(parse_single_int(t)))
    res = memory.compare_replacement(refs, frames)
    for name, r in res.items():
        print(f"\n--- {name} ({r['faults']} faults, {r['fault_rate'] * 100:.1f}%) ---\n{reporting.trace_table(r)}")
    print("\n" + reporting.table(["Algorithm", "Faults", "Hits"], [[n, r["faults"], r["hits"]] for n, r in res.items()]))
    log.info("memory: paging refs=%d frames=%d faults=%s", len(refs), frames, {n: r["faults"] for n, r in res.items()})


def do_partitions(data):
    parts = ask("Partition sizes: ", lambda t: parse_int_list(t, "partitions"))
    procs = ask("Process sizes: ", lambda t: parse_int_list(t, "processes"))
    rows = []
    for s in ("first", "best", "worst"):
        r = memory.allocate(s, parts, procs)
        rows.append([r["strategy"], r["unplaced"], r["internal_fragmentation"], f"{r['utilisation']:.1f}"])
        print(f"\n{r['strategy']}: " + ", ".join(
            f"P{p['process']}({p['size']})->{'none' if p['partition'] is None else 'part' + str(p['partition'])}"
            for p in r["placements"]))
    print("\n" + reporting.table(["Strategy", "Unplaced", "Internal frag.", "Utilisation %"], rows))
    log.info("memory: partition allocation compared")


def do_deadlock(data):
    dl = data["deadlock"]
    safe = deadlock.is_safe(dl["available"], dl["max"], dl["allocation"])
    print(f"Need matrix: {safe['need']}")
    print("SAFE" if safe["safe"] else "UNSAFE", "->", " -> ".join(safe["sequence"]) or f"stuck: {safe['stuck']}")
    r1 = dl["safe_request"]
    print(f"\nRequest P{r1['pid']} {r1['request']}:", deadlock.request_resources(
        dl["available"], dl["max"], dl["allocation"], r1["pid"], r1["request"]))
    av2, al2 = deadlock.grant(dl["available"], dl["allocation"], r1["pid"], r1["request"])
    r2 = dl["unsafe_request"]
    print(f"Next, request P{r2['pid']} {r2['request']}:", deadlock.request_resources(av2, dl["max"], al2, r2["pid"], r2["request"]))
    d = dl["detect"]
    print("Detection:", deadlock.detect_deadlock(d["available"], d["allocation"], d["request"]))
    log.info("deadlock: safe=%s sequence=%s", safe["safe"], safe["sequence"])


def do_disk(data):
    st = data["storage"]
    head = ask(f"Head position (0-{st['cylinders'] - 1}) [{st['head']}]: ",
               lambda t: parse_single_int(t) if t.strip() else st["head"])
    queue = ask("Request queue: ", lambda t: parse_int_list(t, "queue"))
    try:
        res = storage.run_all(queue, head, st["cylinders"])
    except ValidationError as exc:
        print(f"  ! {exc}")
        log.warning("menu: invalid disk input - %s", exc)
        return
    print(reporting.table(["Algorithm", "Service order", "Total movement"],
                          [[n, " ".join(map(str, r["service_order"])), r["total_movement"]] for n, r in res.items()]))
    log.info("storage: disk compared, head=%d, best=%s", head, min(res, key=lambda n: res[n]["total_movement"]))


def do_sysinfo(data):
    try:
        print(system_info())
        log.info("bash: sysinfo.sh ok")
    except BashError as exc:
        print(f"  ! {exc}")
        log.error("bash: %s", exc)


def do_logsummary(data):
    try:
        print(log_summary(reporting.LOG_FILE))
        log.info("bash: log_summary.sh ok")
    except BashError as exc:
        print(f"  ! {exc}")
        log.error("bash: %s", exc)


def do_analysis(data):
    s = analysis.run_everything(data)
    print("Analysis complete. Files written to outputs/ (charts, tables, traces).")
    print(reporting.table(["Dataset", "FCFS", "SJF", "SRTF", "RR", "PRIORITY"],
                          [[g] + [f"{m['avg_waiting']:.1f}" for m in algs.values()] for g, algs in s["cpu"].items()]))


ACTIONS = {"1": do_cpu, "2": do_paging, "3": do_partitions, "4": do_deadlock, "5": do_disk,
           "6": do_sysinfo, "7": do_logsummary, "8": do_analysis}


def menu(data) -> int:
    log.info("main: interactive session started")
    while True:
        print(MENU)
        choice = ask("Select 1-9: ", lambda t: t.strip())
        if choice == "9":
            log.info("main: session ended by user")
            print("Goodbye.")
            return 0
        action = ACTIONS.get(choice)
        if action is None:
            print("  ! choose a number from 1 to 9")
            log.warning("menu: invalid choice '%s'", choice)
            continue
        try:
            action(data)
        except ValidationError as exc:
            print(f"  ! {exc}")
            log.warning("menu: %s", exc)
        except Exception as exc:  # last-resort guard: keep the menu alive
            print(f"  ! unexpected error: {exc}")
            log.error("menu: unexpected %s: %s", type(exc).__name__, exc)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="OSim - integrated OS resource-management simulator")
    ap.add_argument("--auto", action="store_true", help="run all modules without the menu")
    ap.add_argument("--data", default=str(DEFAULT_DATA), help="JSON dataset path")
    args = ap.parse_args(argv)
    try:
        data = analysis.load_dataset(Path(args.data))
    except ValidationError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        log.error("main: %s", exc)
        return 2
    if args.auto:
        log.info("main: --auto run started")
        s = analysis.run_everything(data)
        print("OSim automatic run complete. CPU average waiting times:")
        print(reporting.table(["Dataset", "FCFS", "SJF", "SRTF", "RR", "PRIORITY"],
                              [[g] + [f"{m['avg_waiting']:.1f}" for m in algs.values()] for g, algs in s["cpu"].items()]))
        return 0
    return menu(data)


if __name__ == "__main__":
    sys.exit(main())
