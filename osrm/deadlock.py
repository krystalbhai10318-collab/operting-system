"""Deadlock handling: Banker's safety algorithm, resource-request, detection."""
from __future__ import annotations

from typing import Any, Dict, List

from .validators import ValidationError, validate_banker, validate_request


def need_matrix(maximum, allocation):
    return [[m - a for m, a in zip(mr, ar)] for mr, ar in zip(maximum, allocation)]


def is_safe(available, maximum, allocation) -> Dict[str, Any]:
    validate_banker(available, maximum, allocation)
    need = need_matrix(maximum, allocation)
    work = list(available)
    n = len(maximum)
    finished = [False] * n
    sequence: List[str] = []
    steps = []
    progress = True
    while progress:
        progress = False
        for i in range(n):
            if not finished[i] and all(need[i][j] <= work[j] for j in range(len(work))):
                before = list(work)
                work = [w + a for w, a in zip(work, allocation[i])]
                finished[i] = True
                sequence.append(f"P{i}")
                steps.append({"process": f"P{i}", "work_before": before, "work_after": list(work)})
                progress = True
    return {"safe": all(finished), "sequence": sequence if all(finished) else [],
            "stuck": [f"P{i}" for i in range(n) if not finished[i]], "need": need, "steps": steps}


def request_resources(available, maximum, allocation, pid: int, request) -> Dict[str, Any]:
    validate_banker(available, maximum, allocation)
    if not (0 <= pid < len(maximum)):
        raise ValidationError(f"process P{pid} does not exist")
    req = validate_request(request, len(available))
    need = need_matrix(maximum, allocation)
    if any(r > n for r, n in zip(req, need[pid])):
        return {"granted": False, "reason": "request exceeds the process's declared maximum need"}
    if any(r > a for r, a in zip(req, available)):
        return {"granted": False, "reason": "resources not available - process must wait"}
    new_av = [a - r for a, r in zip(available, req)]
    new_al = [list(r) for r in allocation]
    new_al[pid] = [a + r for a, r in zip(new_al[pid], req)]
    result = is_safe(new_av, maximum, new_al)
    if result["safe"]:
        return {"granted": True, "reason": "state stays safe", "sequence": result["sequence"]}
    return {"granted": False, "reason": "granting would leave an UNSAFE state"}


def detect_deadlock(available, allocation, request) -> Dict[str, Any]:
    """Detection for multi-instance resources (uses current Request matrix, not Need)."""
    n, m = len(allocation), len(available)
    work = list(available)
    finish = [all(a == 0 for a in allocation[i]) for i in range(n)]
    changed = True
    while changed:
        changed = False
        for i in range(n):
            if not finish[i] and all(request[i][j] <= work[j] for j in range(m)):
                work = [w + a for w, a in zip(work, allocation[i])]
                finish[i] = True
                changed = True
    dead = [f"P{i}" for i in range(n) if not finish[i]]
    return {"deadlocked": bool(dead), "processes": dead}


def grant(available, allocation, pid: int, request):
    """Return (new_available, new_allocation) after tentatively granting a request."""
    new_av = [a - r for a, r in zip(available, request)]
    new_al = [list(r) for r in allocation]
    new_al[pid] = [a + r for a, r in zip(new_al[pid], request)]
    return new_av, new_al
