"""Python -> Bash bridge. Runs the helper scripts in /bash with a timeout."""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Sequence

BASH_DIR = Path(__file__).resolve().parent.parent / "bash"


class BashError(RuntimeError):
    """Raised when a Bash helper fails, is missing, or times out."""


def run_script(name: str, args: Sequence[str] = (), timeout: int = 20) -> str:
    script = BASH_DIR / name
    if not script.exists():
        raise BashError(f"script not found: {script}")
    try:
        proc = subprocess.run(["bash", str(script), *map(str, args)], capture_output=True,
                              text=True, timeout=timeout)
    except FileNotFoundError:
        raise BashError("bash is not installed or not on PATH (on Windows use WSL / Git Bash)") from None
    except subprocess.TimeoutExpired:
        raise BashError(f"{name} timed out after {timeout}s") from None
    if proc.returncode != 0:
        raise BashError(f"{name} exited with code {proc.returncode}: {proc.stderr.strip()}")
    return proc.stdout


def system_info() -> str:
    return run_script("sysinfo.sh")


def log_summary(logfile: Path) -> str:
    return run_script("log_summary.sh", [str(logfile)])
