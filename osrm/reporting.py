"""Reporting layer: logger, text tables, Gantt chart, CSV export and PNG charts."""
from __future__ import annotations

import csv
import logging
from pathlib import Path
from typing import Any, Dict, Iterable, List, Sequence

ROOT = Path(__file__).resolve().parent.parent
LOG_FILE = ROOT / "logs" / "activity.log"
OUT = ROOT / "outputs"


def get_logger() -> logging.Logger:
    logger = logging.getLogger("osim")
    if not logger.handlers:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        h = logging.FileHandler(LOG_FILE, encoding="utf-8")
        h.setFormatter(logging.Formatter("%(asctime)s | %(levelname)-7s | %(message)s", "%Y-%m-%d %H:%M:%S"))
        logger.addHandler(h)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    return logger


def table(headers: Sequence[str], rows: Iterable[Sequence[Any]]) -> str:
    rows = [[str(c) for c in r] for r in rows]
    widths = [max(len(str(h)), *(len(r[i]) for r in rows)) if rows else len(str(h)) for i, h in enumerate(headers)]
    line = "+" + "+".join("-" * (w + 2) for w in widths) + "+"
    fmt = lambda cells: "| " + " | ".join(str(c).ljust(w) for c, w in zip(cells, widths)) + " |"
    return "\n".join([line, fmt(headers), line, *(fmt(r) for r in rows), line])


def gantt_text(gantt) -> str:
    bar, scale = "|", " "
    for pid, s, e in gantt:
        cell = max(len(pid) + 2, (e - s))
        bar += pid.center(cell) + "|"
        scale += str(s).ljust(cell + 1)
    scale += str(gantt[-1][2])
    return bar + "\n" + scale


def cpu_table(result: Dict[str, Any]) -> str:
    rows = [[p["pid"], p["arrival"], p["burst"], p["completion"], p["turnaround"], p["waiting"], p["response"]]
            for p in result["processes"]]
    rows.append(["AVG", "", "", "", f"{result['avg_turnaround']:.2f}", f"{result['avg_waiting']:.2f}",
                 f"{result['avg_response']:.2f}"])
    return table(["PID", "Arrival", "Burst", "Completion", "Turnaround", "Waiting", "Response"], rows)


def trace_table(result: Dict[str, Any]) -> str:
    rows = [[t["step"], t["ref"], " ".join(map(str, t["frames"])), "FAULT" if t["fault"] else "hit",
             "" if t["evicted"] is None else t["evicted"]] for t in result["trace"]]
    return table(["Step", "Ref", "Frames", "Result", "Evicted"], rows)


def write_csv(path: Path, headers: Sequence[str], rows: Iterable[Sequence[Any]]) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(headers)
        w.writerows(rows)
    return path


def write_text(path: Path, text: str) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


# ---- charts (matplotlib, headless) ---------------------------------------------
def _plt():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    return plt


def grouped_bar(path: Path, title: str, ylabel: str, groups: List[str], series: Dict[str, List[float]]) -> Path:
    plt = _plt()
    fig, ax = plt.subplots(figsize=(11.7, 6.5), dpi=100)
    n = len(series)
    width = 0.8 / n
    for k, (name, vals) in enumerate(series.items()):
        xs = [i + (k - (n - 1) / 2) * width for i in range(len(groups))]
        bars = ax.bar(xs, vals, width, label=name)
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v, f"{v:.1f}", ha="center", va="bottom", fontsize=7)
    ax.set_xticks(range(len(groups)))
    ax.set_xticklabels(groups)
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.grid(axis="y", alpha=0.3)
    ax.legend()
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return Path(path)


def line_chart(path: Path, title: str, xlabel: str, ylabel: str, xs, series: Dict[str, List[float]]) -> Path:
    plt = _plt()
    fig, ax = plt.subplots(figsize=(11.7, 6.5), dpi=100)
    for name, ys in series.items():
        ax.plot(xs, ys, marker="o", label=name)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.set_xticks(list(xs))
    ax.grid(alpha=0.3)
    ax.legend()
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return Path(path)
