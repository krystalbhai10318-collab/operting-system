"""Central validation layer. Every module and the menu validate input here."""
from __future__ import annotations

from typing import Any, Dict, List, Sequence


class ValidationError(ValueError):
    """Raised when user or dataset input breaks a rule."""


def _is_int(x: Any) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def validate_processes(procs: Sequence[Dict[str, Any]], need_priority: bool = False) -> List[Dict[str, Any]]:
    """Check a process list; return a cleaned copy."""
    if not isinstance(procs, (list, tuple)) or len(procs) == 0:
        raise ValidationError("process list is empty")
    seen = set()
    out = []
    for p in procs:
        if not isinstance(p, dict):
            raise ValidationError("each process must be a dictionary")
        for key in ("pid", "arrival", "burst"):
            if key not in p:
                raise ValidationError(f"process is missing '{key}'")
        pid = str(p["pid"]).strip()
        if not pid:
            raise ValidationError("PID must not be blank")
        if pid in seen:
            raise ValidationError(f"duplicate PID '{pid}'")
        seen.add(pid)
        if not _is_int(p["arrival"]) or p["arrival"] < 0:
            raise ValidationError(f"{pid}: arrival time must be an integer >= 0")
        if not _is_int(p["burst"]) or p["burst"] <= 0:
            raise ValidationError(f"{pid}: burst time must be an integer > 0")
        prio = p.get("priority", 0)
        if not _is_int(prio):
            raise ValidationError(f"{pid}: priority must be an integer")
        if need_priority and "priority" not in p:
            raise ValidationError(f"{pid}: priority is required")
        out.append({"pid": pid, "arrival": p["arrival"], "burst": p["burst"], "priority": prio})
    return out


def validate_quantum(q: Any) -> int:
    if not _is_int(q) or q <= 0:
        raise ValidationError("time quantum must be an integer > 0")
    return q


def validate_frames(n: Any) -> int:
    if not _is_int(n) or not (1 <= n <= 64):
        raise ValidationError("number of frames must be an integer from 1 to 64")
    return n


def validate_reference_string(refs: Any) -> List[int]:
    if not isinstance(refs, (list, tuple)) or len(refs) == 0:
        raise ValidationError("reference string is empty")
    for r in refs:
        if not _is_int(r) or r < 0:
            raise ValidationError(f"page number '{r}' must be an integer >= 0")
    return list(refs)


def validate_sizes(values: Any, name: str) -> List[int]:
    if not isinstance(values, (list, tuple)) or len(values) == 0:
        raise ValidationError(f"{name} list is empty")
    for v in values:
        if not _is_int(v) or v <= 0:
            raise ValidationError(f"{name} sizes must be integers > 0")
    return list(values)


def validate_banker(available: Any, maximum: Any, allocation: Any) -> None:
    """Check shapes and that allocation <= maximum."""
    if not isinstance(available, (list, tuple)) or not available:
        raise ValidationError("available vector is empty")
    m = len(available)
    if any((not _is_int(a)) or a < 0 for a in available):
        raise ValidationError("available values must be integers >= 0")
    if not maximum or not allocation or len(maximum) != len(allocation):
        raise ValidationError("max and allocation matrices must have the same number of rows")
    for i, (mx, al) in enumerate(zip(maximum, allocation)):
        if len(mx) != m or len(al) != m:
            raise ValidationError(f"row P{i}: matrices must have {m} columns")
        for a, b in zip(mx, al):
            if not _is_int(a) or not _is_int(b) or a < 0 or b < 0:
                raise ValidationError(f"row P{i}: values must be integers >= 0")
            if b > a:
                raise ValidationError(f"row P{i}: allocation exceeds maximum claim")


def validate_request(request: Any, m: int) -> List[int]:
    if not isinstance(request, (list, tuple)) or len(request) != m:
        raise ValidationError(f"request vector must have {m} values")
    if any((not _is_int(r)) or r < 0 for r in request):
        raise ValidationError("request values must be integers >= 0")
    return list(request)


def validate_disk(queue: Any, head: Any, cylinders: Any) -> None:
    if not _is_int(cylinders) or cylinders < 2:
        raise ValidationError("number of cylinders must be an integer >= 2")
    if not _is_int(head) or not (0 <= head < cylinders):
        raise ValidationError(f"head position must be 0..{cylinders - 1}")
    if not isinstance(queue, (list, tuple)) or len(queue) == 0:
        raise ValidationError("request queue is empty")
    for c in queue:
        if not _is_int(c) or not (0 <= c < cylinders):
            raise ValidationError(f"cylinder {c} is outside 0..{cylinders - 1}")


def parse_int_list(text: str, name: str = "values") -> List[int]:
    """Parse '1 2 3' or '1,2,3' into ints (used by the menu)."""
    parts = text.replace(",", " ").split()
    if not parts:
        raise ValidationError(f"{name}: nothing entered")
    try:
        return [int(x) for x in parts]
    except ValueError:
        raise ValidationError(f"{name}: '{text.strip()}' contains a non-integer") from None
