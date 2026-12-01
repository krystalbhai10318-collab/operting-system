"""CPU scheduling: FCFS, SJF, SRTF, Round Robin, Priority (non-preemptive).

Every function returns a plain dictionary (see _finish) so the menu, CSV
writer and chart code all consume the same structure.
Gantt = list of (pid, start, end); idle time uses the pid 'IDLE'.
"""
from __future__ import annotations

from collections import deque
from typing import Any, Dict, List, Tuple

from .validators import validate_processes, validate_quantum

Gantt = List[Tuple[str, int, int]]


def _add(gantt: Gantt, pid: str, start: int, end: int) -> None:
    if end <= start:
        return
    if gantt and gantt[-1][0] == pid and gantt[-1][2] == start:
        gantt[-1] = (pid, gantt[-1][1], end)
    else:
        gantt.append((pid, start, end))


def _finish(name: str, procs, gantt: Gantt, first_run: Dict[str, int], done: Dict[str, int]) -> Dict[str, Any]:
    rows = []
    for p in procs:
        pid = p["pid"]
        tat = done[pid] - p["arrival"]
        rows.append({
            "pid": pid, "arrival": p["arrival"], "burst": p["burst"], "priority": p["priority"],
            "start": first_run[pid], "completion": done[pid],
            "turnaround": tat, "waiting": tat - p["burst"],
            "response": first_run[pid] - p["arrival"],
        })
    n = len(rows)
    busy = sum(e - s for pid, s, e in gantt if pid != "IDLE")
    span = gantt[-1][2] - gantt[0][1] if gantt else 0
    run_segments = [g for g in gantt if g[0] != "IDLE"]
    switches = sum(1 for a, b in zip(run_segments, run_segments[1:]) if a[0] != b[0])
    return {
        "algorithm": name, "gantt": gantt, "processes": rows,
        "avg_waiting": sum(r["waiting"] for r in rows) / n,
        "avg_turnaround": sum(r["turnaround"] for r in rows) / n,
        "avg_response": sum(r["response"] for r in rows) / n,
        "context_switches": switches,
        "cpu_utilization": 100.0 * busy / span if span else 0.0,
        "makespan": gantt[-1][2] if gantt else 0,
    }


def _non_preemptive(name: str, procs_in, key) -> Dict[str, Any]:
    procs = validate_processes(procs_in)
    pending = sorted(procs, key=lambda p: (p["arrival"], procs.index(p)))
    t, gantt, first, done = 0, [], {}, {}
    while pending:
        ready = [p for p in pending if p["arrival"] <= t]
        if not ready:
            nxt = min(p["arrival"] for p in pending)
            _add(gantt, "IDLE", t, nxt)
            t = nxt
            continue
        p = min(ready, key=lambda q: key(q) + (q["arrival"], procs.index(q)))
        first[p["pid"]] = t
        _add(gantt, p["pid"], t, t + p["burst"])
        t += p["burst"]
        done[p["pid"]] = t
        pending.remove(p)
    return _finish(name, procs, gantt, first, done)


def fcfs(procs):
    return _non_preemptive("FCFS", procs, lambda p: (p["arrival"],))


def sjf(procs):
    return _non_preemptive("SJF", procs, lambda p: (p["burst"],))


def priority(procs):
    """Non-preemptive; a lower number means a higher priority."""
    return _non_preemptive("PRIORITY", procs, lambda p: (p["priority"],))


def srtf(procs_in):
    procs = validate_processes(procs_in)
    remaining = {p["pid"]: p["burst"] for p in procs}
    t, gantt, first, done = 0, [], {}, {}
    while len(done) < len(procs):
        ready = [p for p in procs if p["arrival"] <= t and p["pid"] not in done]
        if not ready:
            nxt = min(p["arrival"] for p in procs if p["pid"] not in done)
            _add(gantt, "IDLE", t, nxt)
            t = nxt
            continue
        p = min(ready, key=lambda q: (remaining[q["pid"]], q["arrival"], procs.index(q)))
        first.setdefault(p["pid"], t)
        future = [q["arrival"] for q in procs if q["arrival"] > t and q["pid"] not in done]
        run = remaining[p["pid"]]
        if future:
            run = min(run, min(future) - t)  # re-evaluate at the next arrival
        _add(gantt, p["pid"], t, t + run)
        t += run
        remaining[p["pid"]] -= run
        if remaining[p["pid"]] == 0:
            done[p["pid"]] = t
    return _finish("SRTF", procs, gantt, first, done)


def round_robin(procs_in, quantum: int = 4):
    procs = validate_processes(procs_in)
    q = validate_quantum(quantum)
    order = sorted(procs, key=lambda p: (p["arrival"], procs.index(p)))
    remaining = {p["pid"]: p["burst"] for p in procs}
    t, gantt, first, done = 0, [], {}, {}
    queue: deque = deque()
    i = 0

    def admit(now):
        nonlocal i
        while i < len(order) and order[i]["arrival"] <= now:
            queue.append(order[i])
            i += 1

    admit(t)
    while len(done) < len(procs):
        if not queue:
            nxt = order[i]["arrival"]
            _add(gantt, "IDLE", t, nxt)
            t = nxt
            admit(t)
            continue
        p = queue.popleft()
        pid = p["pid"]
        first.setdefault(pid, t)
        run = min(q, remaining[pid])
        _add(gantt, pid, t, t + run)
        t += run
        remaining[pid] -= run
        admit(t)                      # new arrivals join before the preempted job
        if remaining[pid] > 0:
            queue.append(p)
        else:
            done[pid] = t
    return _finish(f"RR(q={q})", procs, gantt, first, done)


ALGORITHMS = {"FCFS": fcfs, "SJF": sjf, "SRTF": srtf, "PRIORITY": priority}


def run_all(procs, quantum: int = 4) -> Dict[str, Dict[str, Any]]:
    out = {name: fn(procs) for name, fn in ALGORITHMS.items()}
    out[f"RR(q={quantum})"] = round_robin(procs, quantum)
    order = ["FCFS", "SJF", "SRTF", f"RR(q={quantum})", "PRIORITY"]
    return {k: out[k] for k in order}
