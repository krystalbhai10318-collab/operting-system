"""Disk scheduling: FCFS, SSTF, SCAN, C-SCAN, LOOK, C-LOOK.

Head moves toward higher cylinders first for the SCAN family. The return jump of
C-SCAN / C-LOOK is counted in total head movement.
"""
from __future__ import annotations

from typing import Any, Dict, List

from .validators import validate_disk


def _result(name, head, path):
    total = sum(abs(a - b) for a, b in zip([head] + path, path))
    return {"algorithm": name, "head_path": [head] + path, "service_order": [], "total_movement": total}


def _with_order(res, order):
    res["service_order"] = order
    return res


def fcfs(queue, head, cylinders):
    validate_disk(queue, head, cylinders)
    return _with_order(_result("FCFS", head, list(queue)), list(queue))


def sstf(queue, head, cylinders):
    validate_disk(queue, head, cylinders)
    left, cur, order = list(queue), head, []
    while left:
        nxt = min(left, key=lambda c: (abs(c - cur), c))
        left.remove(nxt)
        order.append(nxt)
        cur = nxt
    return _with_order(_result("SSTF", head, order), order)


def _split(queue, head):
    up = sorted(c for c in queue if c >= head)
    down = sorted((c for c in queue if c < head), reverse=True)
    return up, down


def scan(queue, head, cylinders):
    """Elevator: sweep up to the last cylinder, then reverse (only if requests lie below)."""
    validate_disk(queue, head, cylinders)
    up, down = _split(queue, head)
    path = up + [cylinders - 1] + down if down else up
    return _with_order(_result("SCAN", head, path), up + down)


def cscan(queue, head, cylinders):
    validate_disk(queue, head, cylinders)
    up, down = _split(queue, head)
    low = sorted(down)
    path = up + ([cylinders - 1, 0] + low if low else [])
    return _with_order(_result("C-SCAN", head, path), up + low)


def look(queue, head, cylinders):
    validate_disk(queue, head, cylinders)
    up, down = _split(queue, head)
    return _with_order(_result("LOOK", head, up + down), up + down)


def clook(queue, head, cylinders):
    validate_disk(queue, head, cylinders)
    up, down = _split(queue, head)
    low = sorted(down)
    return _with_order(_result("C-LOOK", head, up + low), up + low)


ALGORITHMS = {"FCFS": fcfs, "SSTF": sstf, "SCAN": scan, "C-SCAN": cscan, "LOOK": look, "C-LOOK": clook}


def run_all(queue, head, cylinders) -> Dict[str, Dict[str, Any]]:
    return {n: f(queue, head, cylinders) for n, f in ALGORITHMS.items()}
