"""Run the native Dashboard repeat cases. The sampling rules also judge historical recordings."""
from __future__ import annotations

import argparse
from collections import Counter
import os
from pathlib import Path
from statistics import median_low
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import repeatcheck  # noqa: E402
from repeatcheck import ROOT, CheckError  # noqa: E402

PAGES = ("overview", "pending", "history", "statistics", "diagnostics", "settings")
# Each action: N, the turn it is a whole number of, and what it must be seen to do.
ACTIONS = {
    "unchanged": (12, 6, ("refresh",)),
    "changed": (12, 6, ("refresh",)),
    "failed": (6, 6, ("refresh", "failed")),
    "late": (6, 6, ("refresh", "late")),
    "pages": (4, 1, tuple("page " + page for page in PAGES)),
    "opened": (2, 2, ("opened",)),
    "widgets": (3, 1, ("Transition", "AsideLabel", "AsideLabel aside", "HaloDot", "SoftDayScene", "PillHint", "BusyHold", "SkeletonWait",
                       "Skeleton", "SoftPage", "SoftScrollBar", "SoftReveal")),
    "questions": (4, 1, ("failure seen", "failure read", "called", "preview", "power off seen", "conversation message", "once words",
                         "logs", "detection check")),
    "shown": (2, 1, ("tip", "tip gone", "menu", "menu gone", "list", "list gone", "confetti", "caption tip", "scene beat", "taskbar mark",
                     "conversation message", "once words", "logs", "detection check", "repair", "compatibility refreshed", "started",
                     "settings watched")),
    "mixed": (6, 6, tuple("page " + page for page in PAGES) + ("changed", "failed", "late", "preview", "logs")),
}
# The advanced edition's alone, and what its bridge says to what the waits ask: that the thing waited for is there.
# N=12 gives 24 differences for the two native checks below.
EDITION = {"waits": (12, 1, ("account wait", "accounts wait", "report wait", "hourly wait", "chat wait"))}
# Growth known to be there, and why; judged as repeatcheck.KNOWN is.
KNOWN = {
    "opened": {"path": ("windows kept after Dispose", "NavButton.widths"), "numbers": ("managed", "gdi", "handles", "heap", "heaps"),
               "fix": "v0.6.28 decides",
               "why": "a closed Dashboard stays alive after Dispose (1.6 MB and 2 GDI objects a window), held by nothing the walk "
                      "follows (no static of ours, no message filter, idle handler or SystemEvents listener), and NavButton's "
                      "widths are remembered by the Font object, which each window makes anew; harmless where a closed window "
                      "ends its process, which a person's always does (a language or theme change opens a new process)"},
}
# Caches that let everything go at a size of their own: a rise below it is them filling, not growth.
BOUNDED = {"Soft.wrapped": 4097, "Soft.measured": 4097, "WrapLabel.remembered": 8192}

# The most one refresh that says nothing new may hand out, by step: twice what it was measured at on 2026-12-20 for the reading of
# the reply (2,216 bytes of it where nothing changed, 283,064 before that was mended), and a third over it for the whole.
HANDED_OUT = {"reply parsed": 60000, "snapshot applied and laid out": 450000}
# The advanced edition's snapshot carries its page's data too: 455,163 bytes a refresh measured for it on 2026-12-21 (the seat
# fastfull's run of test_repeat_advanced), and a third over it, by the same rule.
HANDED_OUT_ADVANCED = {**HANDED_OUT, "snapshot applied and laid out": 610000}


NATIVE = ("heap", "heaps")
# Judged by the whole stretch, and by two more where it rose, not by the single steps (SampleHeaps in the C#): `opened`, whose
# two numbers are known growth, and `shown`, whose four steps are too few for Windows' own movement in it (repeatcheck.HELD;
# steps of 5 to 49 KB a repetition with nothing kept, 2026-12-22).
WHOLE = ("opened", "shown")


def sampled(action: str) -> tuple:
    return () if action in WHOLE else NATIVE


# All contiguous windows of allocated bytes in the three 192-reading recordings (2026-12-22).
# Inject k bytes every 1st, 2nd or 3rd repetition, trying every phase. For each frequency the pair is the
# smallest integer k caught everywhere / the first k from which every larger k is caught too (4 KiB allowance).
# Exact cancellations can hide an isolated larger k. Clean maxima are in bytes per step and bytes in total.
# steps   windows   max low median   max kept   every step   every 2nd    every 3rd
#    12       540                0       3144    1366/1573   7241/11333   81153/93433
#    24       504                0       3144      171/171    2049/3145    9077/10377
def unmatched(steps: list) -> list:
    """Pair equal steps up and down one for one, in either order. An unrelated release cannot offset a leak."""
    up = Counter(step for step in steps if step > 0)
    down = Counter(-step for step in steps if step < 0)
    return sorted((up - down).elements())


def native_growth(found: dict) -> list[str]:
    """Steady growth and intermittent growth, both against the allowance for the entire stretch."""
    reps = 2 * int(found["times"])
    # Each reply keeps different rows. Compare the state after each complete cycle of the three replies.
    stride = 3 if found["action"] == "changed" else 1
    slopes = found["native slopes"] = {}
    kept = found["native kept"] = {}
    wrong = []
    for name in sampled(found["action"]):
        steps = found.get("native", {}).get(name, [])
        if len(steps) != reps:
            raise CheckError("expected %d differences for %s, got %d; rebuild the window check" % (reps, name, len(steps)))
        if stride > 1:
            steps = [sum(steps[i:i + stride]) for i in range(0, reps, stride)]
        count = len(steps)
        most = repeatcheck.allowance(found, name)
        middle = median_low(steps)
        slopes[name] = middle / stride
        if count >= 12:
            drop = (count + 4) // 5
            kept[name] = sum(unmatched(steps)[:-drop])
        if middle * count > most:
            wrong.append("%s grew by %g bytes a repetition (low median of %d steps; allowance %d over %d)" %
                         (name, slopes[name], count, most, reps))
        elif name in kept and kept[name] > most:
            wrong.append(f"{name} kept {kept[name]:,} bytes over {count} steps that no step gave back "
                         f"(the {drop} largest left out; allowance {most})")
    return wrong


def judge(found: dict) -> list[str]:
    native = native_growth(found)
    found.setdefault("once", [])
    found = dict(found)
    kept = found.get("windows kept")
    if kept:
        found["rising"] = found["rising"] + [{"path": "windows kept after Dispose", "n": kept[0], "2n": kept[1], "4n": kept[2]}]
    wrong = []
    if found["action"] == "unchanged":
        wrong = ["%s handed out %d bytes a refresh (at most %d)" % (step, found["bytes a refresh"][step], most)
                 for step, most in (HANDED_OUT_ADVANCED if found.get("edition") == "advanced" else HANDED_OUT).items()
                 if found.get("bytes a refresh", {}).get(step, 0) > most]
    musts = {**ACTIONS, **EDITION}[found["action"]][2] + (("page advanced",) if found.get("edition") == "advanced" and found["action"] == "pages" else ())
    return wrong + native + repeatcheck.judge(found, KNOWN, musts, BOUNDED, sampled=sampled(found["action"]))




def native(*, advanced: bool = False, plant: bool = False) -> subprocess.CompletedProcess:
    """Run only the repeat case. A build error must never count as finding a planted leak."""
    command = ["cargo", "test", "--release", "--locked", "-j", "2"]
    env = os.environ.copy()
    env.pop("CAR_WINDOW_PLANT", None)
    if advanced:
        if plant:
            raise ValueError("only the standard window has a leak plant")
        folder = ROOT / "src" / "advanced" / "rust"
        command += ["-p", "car-adv-window", "--lib", "ledger_tests::window::the_editions_pages_keep_nothing_over_their_rounds",
                    "--", "--exact"]
    else:
        folder = ROOT / "src" / "rust"
        command += ["-p", "car-window", "--test", "repeat_window"]
        if plant:
            env["CAR_WINDOW_PLANT"] = "1"
    return subprocess.run(command, cwd=folder, env=env, encoding="utf-8", errors="replace", stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, creationflags=repeatcheck.FLAGS, stdin=subprocess.DEVNULL)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--advanced", action="store_true")
    options.add_argument("--plant", action="store_true")
    args = parser.parse_args()
    done = native(advanced=args.advanced, plant=args.plant)
    print(done.stdout)
    return done.returncode


if __name__ == "__main__":
    sys.exit(main())
