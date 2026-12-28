"""Ask the Rust painter for mask samples and shadow alpha, without a window."""
import json
import os
from pathlib import Path
import subprocess

# record_looks.py still imports these for its own offline picture generator.
CSC = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe"
CREATE_NO_WINDOW = 0x08000000


def available():
    return os.name == "nt"


def ask(lines) -> list:
    lines = list(lines)
    workspace = Path(__file__).resolve().parents[1] / "src" / "rust"
    result = subprocess.run(
        ["cargo", "test", "--offline", "--locked", "-j", "3", "-p", "car-ui", "--lib",
         "window_shadow_samples", "--", "--nocapture"],
        cwd=workspace, env=dict(os.environ, CAR_TEST_SHADOW_LINES="\n".join(lines)),
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=600, creationflags=CREATE_NO_WINDOW)
    if result.returncode:
        raise AssertionError(result.stderr[-2000:] + result.stdout[-2000:])
    grids = [json.loads(row[5:]) for row in result.stdout.splitlines() if row.startswith("MASK ")]
    if len(grids) != len(lines):
        raise AssertionError("missing Rust mask answers")
    return grids
