"""Phase-3 analysis: comparisons across algorithms, datasets and parameters."""
from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any, Dict, List

from . import deadlock, memory, reporting, scheduler, storage
from .validators import ValidationError

CPU_ORDER = ["FCFS", "SJF", "SRTF", "RR", "PRIORITY"]


def load_dataset(path: Path) -> Dict[str, Any]:
    """Load the JSON dataset; raise ValidationError on a missing or corrupt file."""
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        raise ValidationError(f"dataset file not found: {path}") from None
    except json.JSONDecodeError as exc:
        raise ValidationError(f"dataset file is corrupt JSON: {exc}") from None
    for key in ("cpu", "memory", "deadlock", "storage"):
        if key not in data:
            raise ValidationError(f"dataset is missing the '{key}' section")
    return data


def random_workload(seed: int, n: int = 10) -> List[Dict[str, Any]]:
    rnd = random.Random(seed)
    return [{"pid": f"P{i + 1}", "arrival": rnd.randint(0, 15), "burst": rnd.randint(1, 12),
             "priority": rnd.randint(1, 5)} for i in range(n)]


def cpu_for_dataset(procs, quantum: int) -> Dict[str, Dict[str, Any]]:
    return scheduler.run_all(procs, quantum)


def cpu_random_mean(count: int = 30, quantum: int = 4) -> Dict[str, Dict[str, float]]:
    """Mean metrics over `count` seeded random workloads (seeds 0..count-1)."""
    keys = ["avg_waiting", "avg_turnaround", "avg_response", "context_switches"]
    acc: Dict[str, Dict[str, float]] = {}
    for seed in range(count):
        for name, res in scheduler.run_all(random_workload(seed), quantum).items():
            slot = acc.setdefault(name, {k: 0.0 for k in keys})
            for k in keys:
                slot[k] += res[k] / count
    return acc


def cpu_comparison(data: Dict[str, Any]) -> Dict[str, Dict[str, Dict[str, float]]]:
    q = data["cpu"].get("quantum", 4)
    out: Dict[str, Dict[str, Dict[str, float]]] = {}
    for key, ds in data["cpu"]["datasets"].items():
        res = cpu_for_dataset(ds["processes"], q)
        out[f"{key}: {ds['label']}"] = {n: {k: r[k] for k in ("avg_waiting", "avg_turnaround", "avg_response",
                                                              "context_switches")} for n, r in res.items()}
    out["D: 30 random (mean)"] = cpu_random_mean(30, q)
    return out


def belady_demo(refs) -> Dict[str, Any]:
    f3 = {n: r["faults"] for n, r in memory.compare_replacement(refs, 3).items()}
    f4 = {n: r["faults"] for n, r in memory.compare_replacement(refs, 4).items()}
    return {"3_frames": f3, "4_frames": f4, "anomaly_in": [n for n in f3 if f4[n] > f3[n]]}


def run_everything(data: Dict[str, Any], out: Path = reporting.OUT, log=None) -> Dict[str, Any]:
    """Run all four modules on the dataset and write tables, traces and charts."""
    log = log or reporting.get_logger()
    summary: Dict[str, Any] = {}
    q = data["cpu"].get("quantum", 4)

    # ---- CPU ----
    comp = cpu_comparison(data)
    groups = list(comp)
    names = list(next(iter(comp.values())))
    reporting.grouped_bar(out / "charts" / "cpu_avg_waiting.png", f"Average waiting time by algorithm (RR quantum={q})",
                          "time units", groups, {n: [comp[g][n]["avg_waiting"] for g in groups] for n in names})
    reporting.grouped_bar(out / "charts" / "cpu_avg_turnaround.png", "Average turnaround time by algorithm",
                          "time units", groups, {n: [comp[g][n]["avg_turnaround"] for g in groups] for n in names})
    reporting.grouped_bar(out / "charts" / "cpu_avg_response.png", "Average response time by algorithm",
                          "time units", groups, {n: [comp[g][n]["avg_response"] for g in groups] for n in names})
    rows = [[g, n, f"{m['avg_waiting']:.2f}", f"{m['avg_turnaround']:.2f}", f"{m['avg_response']:.2f}",
             f"{m['context_switches']:.1f}"] for g in groups for n, m in comp[g].items()]
    reporting.write_csv(out / "tables" / "cpu_comparison.csv",
                        ["dataset", "algorithm", "avg_waiting", "avg_turnaround", "avg_response", "context_switches"], rows)
    first = next(iter(data["cpu"]["datasets"].values()))["processes"]
    text = []
    for n, r in scheduler.run_all(first, q).items():
        text += [f"=== {n} ===", reporting.cpu_table(r), reporting.gantt_text(r["gantt"]), ""]
    reporting.write_text(out / "traces" / "cpu_trace_dataset_A.txt", "\n".join(text))
    summary["cpu"] = comp
    log.info("analysis: CPU comparison written (%d datasets)", len(groups))

    # ---- memory ----
    mem = data["memory"]
    pf_rows, fig_series = [], {}
    for key, refs in mem["reference_strings"].items():
        series = memory.faults_vs_frames(refs, mem.get("max_frames", 7))
        reporting.line_chart(out / "charts" / f"page_faults_{key}.png", f"Page faults vs frames - {key} ({len(refs)} refs)",
                             "Number of frames", "Page faults", range(1, mem.get("max_frames", 7) + 1), series)
        for alg, vals in series.items():
            pf_rows.append([key, alg] + vals)
        fig_series[key] = series
    reporting.write_csv(out / "tables" / "page_faults.csv",
                        ["string", "algorithm"] + [f"{k}_frames" for k in range(1, mem.get("max_frames", 7) + 1)], pf_rows)
    belady = belady_demo(mem["reference_strings"]["belady"])
    reporting.line_chart(out / "charts" / "belady_anomaly.png", "Belady's anomaly (FIFO) - string 1,2,3,4,1,2,5,1,2,3,4,5",
                         "Number of frames", "Page faults", range(1, 8),
                         memory.faults_vs_frames(mem["reference_strings"]["belady"], 7))
    trace = memory.lru(mem["reference_strings"]["textbook"], mem.get("frames", 3))
    reporting.write_text(out / "traces" / "lru_trace.txt", reporting.trace_table(trace))
    parts = [memory.allocate(s, mem["partitions"], mem["processes"]) for s in ("first", "best", "worst")]
    reporting.write_csv(out / "tables" / "partition_allocation.csv",
                        ["strategy", "unplaced", "internal_fragmentation", "utilisation_pct"],
                        [[p["strategy"], p["unplaced"], p["internal_fragmentation"], f"{p['utilisation']:.1f}"] for p in parts])
    summary["memory"] = {"belady": belady, "partitions": parts}
    log.info("analysis: memory results written")

    # ---- deadlock ----
    dl = data["deadlock"]
    safe = deadlock.is_safe(dl["available"], dl["max"], dl["allocation"])
    grant_req = dl["safe_request"]
    ok = deadlock.request_resources(dl["available"], dl["max"], dl["allocation"], grant_req["pid"], grant_req["request"])
    av2, al2 = deadlock.grant(dl["available"], dl["allocation"], grant_req["pid"], grant_req["request"])
    bad_req = dl["unsafe_request"]
    bad = deadlock.request_resources(av2, dl["max"], al2, bad_req["pid"], bad_req["request"])
    det = deadlock.detect_deadlock(dl["detect"]["available"], dl["detect"]["allocation"], dl["detect"]["request"])
    lines = [f"Safe state: {safe['safe']}   sequence: {' -> '.join(safe['sequence'])}",
             f"Need matrix: {safe['need']}", "",
             f"Request P{grant_req['pid']} {grant_req['request']}: granted={ok['granted']} ({ok['reason']})",
             f"Then request P{bad_req['pid']} {bad_req['request']}: granted={bad['granted']} ({bad['reason']})",
             f"Detection example: deadlocked={det['deadlocked']} processes={det['processes']}"]
    reporting.write_text(out / "traces" / "deadlock_trace.txt", "\n".join(lines))
    summary["deadlock"] = {"safe": safe, "grant": ok, "unsafe": bad, "detect": det}
    log.info("analysis: deadlock results written (safe=%s)", safe["safe"])

    # ---- storage ----
    st = data["storage"]
    queues = dict(st["queues"])
    disk_rows, series = [], {}
    for qn, spec in queues.items():
        res = storage.run_all(spec["requests"], spec["head"], st["cylinders"])
        for alg, r in res.items():
            series.setdefault(alg, []).append(r["total_movement"])
            disk_rows.append([qn, alg, r["total_movement"]])
    reporting.grouped_bar(out / "charts" / "disk_head_movement.png", "Total head movement by disk-scheduling algorithm",
                          "cylinders", list(queues), series)
    reporting.write_csv(out / "tables" / "disk_head_movement.csv", ["queue", "algorithm", "total_movement"], disk_rows)
    summary["storage"] = {qn: {a: v for _, a, v in [r for r in disk_rows if r[0] == qn]} for qn in queues}
    log.info("analysis: disk results written (%d queues)", len(queues))
    return summary
