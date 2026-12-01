"""Memory management: page replacement (FIFO / LRU / OPT) and partition allocation."""
from __future__ import annotations

from typing import Any, Dict, List

from .validators import validate_frames, validate_reference_string, validate_sizes


def _run(name: str, refs_in, frames_in, choose_victim) -> Dict[str, Any]:
    refs = validate_reference_string(refs_in)
    frames = validate_frames(frames_in)
    mem: List[int] = []                 # insertion order (oldest first)
    last_used: Dict[int, int] = {}
    trace, faults = [], 0
    for i, page in enumerate(refs):
        fault, evicted = False, None
        if page not in mem:
            fault = True
            faults += 1
            if len(mem) == frames:
                evicted = choose_victim(mem, last_used, refs, i)
                mem.remove(evicted)
            mem.append(page)
        last_used[page] = i
        trace.append({"step": i + 1, "ref": page, "frames": list(mem), "fault": fault, "evicted": evicted})
    return {"algorithm": name, "frames": frames, "faults": faults, "hits": len(refs) - faults,
            "fault_rate": faults / len(refs), "trace": trace}


def fifo(refs, frames):
    return _run("FIFO", refs, frames, lambda mem, lu, r, i: mem[0])


def lru(refs, frames):
    return _run("LRU", refs, frames, lambda mem, lu, r, i: min(mem, key=lambda p: lu[p]))


def _opt_victim(mem, lu, refs, i):
    def next_use(p):
        for j in range(i + 1, len(refs)):
            if refs[j] == p:
                return j
        return float("inf")              # never used again -> best victim
    return max(mem, key=lambda p: (next_use(p), -mem.index(p)))


def opt(refs, frames):
    return _run("OPT", refs, frames, _opt_victim)


REPLACEMENT = {"FIFO": fifo, "LRU": lru, "OPT": opt}


def compare_replacement(refs, frames) -> Dict[str, Dict[str, Any]]:
    return {n: f(refs, frames) for n, f in REPLACEMENT.items()}


def faults_vs_frames(refs, max_frames: int) -> Dict[str, List[int]]:
    return {n: [f(refs, k)["faults"] for k in range(1, max_frames + 1)] for n, f in REPLACEMENT.items()}


# ---- fixed-partition allocation ------------------------------------------------
def allocate(strategy: str, partitions_in, processes_in) -> Dict[str, Any]:
    parts = validate_sizes(partitions_in, "partition")
    procs = validate_sizes(processes_in, "process")
    free = list(parts)
    taken = [False] * len(parts)
    placements, internal = [], 0
    for idx, size in enumerate(procs):
        cand = [i for i, p in enumerate(parts) if not taken[i] and p >= size]
        if not cand:
            placements.append({"process": idx + 1, "size": size, "partition": None, "waste": None})
            continue
        if strategy == "first":
            pick = cand[0]
        elif strategy == "best":
            pick = min(cand, key=lambda i: parts[i] - size)
        elif strategy == "worst":
            pick = max(cand, key=lambda i: parts[i] - size)
        else:
            raise ValueError("strategy must be first, best or worst")
        taken[pick] = True
        waste = parts[pick] - size
        internal += waste
        placements.append({"process": idx + 1, "size": size, "partition": pick + 1, "waste": waste})
    placed = [p for p in placements if p["partition"] is not None]
    used = sum(p["size"] for p in placed)
    return {"strategy": f"{strategy}-fit", "placements": placements,
            "unplaced": len(procs) - len(placed), "internal_fragmentation": internal,
            "utilisation": 100.0 * used / sum(parts)}
