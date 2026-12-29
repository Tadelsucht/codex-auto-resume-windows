"""Measure trusted Windows release payloads in disposable homes."""

from __future__ import annotations

import argparse
from collections import defaultdict
from contextlib import contextmanager
import ctypes
from ctypes import wintypes
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import re
import statistics
import subprocess
import sys
import tempfile
import time

TESTS = Path(__file__).resolve().parents[1]
CORE = "codex-auto-resume.exe"
MISSING_ENGINE = Path("D:/car-no-codex/codex.exe")
VERSION = re.compile(r"v?(0\.6\.(?:26|28|29|30))(?:-beta(?:\.\d+)?)?")
GUARDS = ("ENGINE", "POWER", "LAUNCH", "PROCESSES", "SECRETS", "NETWORK")
TIMEOUT = 60


@dataclass(frozen=True)
class Release:
    version: str
    edition: str
    root: Path


def parse_release(value):
    parts = value.split(",", 2)
    if (len(parts) != 3 or not VERSION.fullmatch(parts[0])
            or parts[1] not in ("standard", "advanced") or not parts[2]):
        raise ValueError("expected VERSION,standard|advanced,UNPACKED_PATH for a supported release")
    version, edition, root = parts
    return Release("v" + version.removeprefix("v"), edition, Path(root))


def summary(values):
    values = list(values)
    if not values:
        return dict(n=0, p25=None, median=None, p75=None)
    lower, _, upper = statistics.quantiles(values, method="inclusive") if len(values) > 1 else values * 3
    return dict(n=len(values), p25=lower, median=statistics.median(values), p75=upper)


def rounds(items, count):
    forward = tuple(items)
    for index in range(count):
        yield forward if index % 2 == 0 else forward[::-1]


def opening_numbers(data):
    doc = json.loads(data)
    elapsed = doc.get("snapshot_ms") if isinstance(doc, dict) else None
    memory = doc.get("private_bytes") if isinstance(doc, dict) else None
    if (type(elapsed) not in (int, float) or not math.isfinite(elapsed) or elapsed <= 0
            or type(memory) is not int or memory <= 0):
        raise ValueError("opening probe did not report a full drawing and private bytes")
    return elapsed, memory


def once_completed(code, log):
    if code == 0:
        return True
    expected = (b"watcher started",
                b"initialising Codex adapter failed (ConfigError); no submission was made",
                b"watcher stopped")
    return code == 1 and all(line in log for line in expected)


def is_live_home(path):
    from baseline_common import is_real_home

    resolved = path.resolve()
    configured = (os.environ.get("CODEX_HOME"), os.environ.get("CODEX_AUTO_RESUME_HOME"))
    return is_real_home(resolved) or any(
        value and resolved.is_relative_to(Path(value).resolve()) for value in configured
    )


# The Python tag predates the Rust registry and network guards. Run its own entry
# point behind refguard and refuse registry, network and child creation at the interpreter.
PYTHON_ENTRY = """
import sys
def offline(event, args):
    if event.startswith("winreg."):
        raise FileNotFoundError(2, "scratch registry has no entries")
    if event.startswith(("socket.", "subprocess.")) or event in ("os.startfile", "os.system"):
        raise PermissionError("operation disabled in the measurement home")
sys.addaudithook(offline)
sys.argv.pop(0)
__file__ = sys.argv[0]
with open(__file__, "rb") as script:
    exec(compile(script.read(), __file__, "exec"))
"""


class Payload:
    def __init__(self, release, smoke):
        self.release = release
        root = release.root.resolve(strict=True)
        if is_live_home(root):
            raise ValueError("name an unpacked archive or build directory")
        self.installed = root / "payload" if (root / "payload").is_dir() else root
        if is_live_home(self.installed):
            raise ValueError("name an unpacked archive or build directory")
        self.packaged = (self.installed / "app").is_dir()
        prefix = "CodexAutoResume" + ("-Advanced" if release.edition == "advanced" else "")
        setup_name = f"{prefix}-Setup-{release.version}.exe"
        self.setup = next((path for path in (root / setup_name, root.parent / setup_name)
                           if path.is_file() and not is_live_home(path)), None)
        self.legacy = VERSION.fullmatch(release.version)[1] == "0.6.26"
        if self.legacy:
            from refguard import boot

            script = self.installed / "app" / "src" / "auto_resume.py"
            runtime = self.installed / "runtime" / "python.exe"
            self.command = [runtime, "-B", "-X", "disable-remote-debug", "-c",
                            boot([script.parent]), PYTHON_ENTRY, script]
            required = [runtime, script]
        else:
            binary = self.installed / "app" / "bin" / CORE
            if smoke and not self.packaged:
                binary = root / CORE
            self.command = [binary]
            required = [binary]
        if any(not path.is_file() or is_live_home(path) for path in required):
            raise ValueError(f"{release.version} {release.edition}: usable release entry point missing")

    @property
    def key(self):
        return self.release.version, self.release.edition


def environment(base, codex):
    from baseline_common import scratch_environment
    from refguard import HOMES

    env = scratch_environment(base)
    # Keep only OS bootstrap variables from the caller, plus the scratch overrides.
    system = {"SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "COMSPEC", "PATHEXT"}
    scratch = {"LOCALAPPDATA", "APPDATA", "USERPROFILE", "HOME", "CODEX_HOME", "CODEX_AUTO_RESUME_DESKTOP"}
    env = {key: value for key, value in env.items()
           if key.upper() in system | scratch or key in ("CAR_NO_REAL_REGISTRY", "CAR_NO_REAL_TOAST", "CAR_NO_REAL_IPC")}
    for key in HOMES:
        env.setdefault(key, str(base / "programs"))
    env.update({f"CAR_NO_REAL_{key}": "1" for key in GUARDS})
    env.update(CODEX_HOME=str(codex), CODEX_AUTO_RESUME_CODEX_EXE=str(MISSING_ENGINE),
               CAR_NO_POWER_ACTION="1", TEMP=str(base), TMP=str(base), PATH="",
               PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
    return env


def fixture(root, count):
    from codexsim import CodexHome

    home = CodexHome(root)
    for number in range(count):
        thread = f"00000000-0000-4000-8000-{number:012x}"
        turn = f"00000000-0000-4001-8000-{number:012x}"
        home.add_turn(thread, turn)
        if number < 10:
            home.enqueue(thread, "Synthetic queue item")


class ProcessNumbers:
    def __init__(self):
        from soak import _Counters, _Entry, _kernel, _seconds

        self.kernel = _kernel()
        self.counters = _Counters
        self.entry = _Entry
        self.seconds = _seconds

    def cpu(self, child):
        created, ended, kernel, user = (wintypes.FILETIME() for _ in range(4))
        if not self.kernel.GetProcessTimes(int(child._handle), ctypes.byref(created), ctypes.byref(ended),
                                           ctypes.byref(kernel), ctypes.byref(user)):
            raise ctypes.WinError(ctypes.get_last_error())
        return self.seconds(kernel) + self.seconds(user)

    def resident(self, child):
        counters = self.counters()
        counters.cb = ctypes.sizeof(counters)
        handles = wintypes.DWORD()
        handle = int(child._handle)
        if (not self.kernel.K32GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb)
                or not self.kernel.GetProcessHandleCount(handle, ctypes.byref(handles))):
            raise ctypes.WinError(ctypes.get_last_error())
        return {"private_bytes": counters.PrivateUsage, "handles": handles.value,
                "threads": self.threads(child)}

    def threads(self, child):
        # Toolhelp provides the count in the process row. Read only our child's count.
        snapshot = self.kernel.CreateToolhelp32Snapshot(2, 0)
        if snapshot in (None, ctypes.c_void_p(-1).value):
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            entry = self.entry()
            entry.dwSize = ctypes.sizeof(entry)
            more = self.kernel.Process32FirstW(snapshot, ctypes.byref(entry))
            while more:
                if entry.th32ProcessID == child.pid:
                    return entry.cntThreads
                more = self.kernel.Process32NextW(snapshot, ctypes.byref(entry))
        finally:
            self.kernel.CloseHandle(snapshot)
        raise RuntimeError("watcher was absent from the process snapshot")


@contextmanager
def child_process(argv, env, cwd, stdout, stderr):
    for attempt in range(8):
        started = time.perf_counter()
        try:
            child = subprocess.Popen(argv, env=env, cwd=cwd, stdin=subprocess.DEVNULL,
                                     stdout=stdout, stderr=stderr, creationflags=subprocess.CREATE_NO_WINDOW)
            break
        except OSError as exc:
            if attempt == 7 or (getattr(exc, "winerror", None) != 32 and "0x80070020" not in str(exc)):
                raise
            time.sleep(1)
    with child:
        try:
            yield child, started
        finally:
            if child.poll() is None:
                child.kill()
            child.wait(timeout=TIMEOUT)


def command(argv, env, cwd, numbers, *, cpu=False):
    with tempfile.TemporaryFile(dir=cwd) as output:
        with child_process(argv, env, cwd, output, subprocess.DEVNULL) as (child, started):
            code = child.wait(timeout=TIMEOUT)
            elapsed = (time.perf_counter() - started) * 1000
            used = numbers.cpu(child) if cpu else None
        output.seek(0)
        return code, output.read(1024 * 1024), elapsed, used


def wait_for_start(child, home, diagnostic):
    deadline = time.perf_counter() + 15
    files = (home / "logs" / "auto-resume.log", diagnostic)
    while time.perf_counter() < deadline and child.poll() is None:
        for path in files:
            try:
                with path.open("rb") as stream:
                    if b"watcher started" in stream.read(65536):
                        return time.perf_counter()
            except FileNotFoundError:
                pass
        time.sleep(0.1)
    raise RuntimeError(f"foreground watcher did not report readiness (exit {child.poll()})")


def resident(argv, env, cwd, home, times, numbers):
    diagnostic = cwd / "watcher.stderr"
    with diagnostic.open("wb") as stderr:
        with child_process(argv, env, cwd, subprocess.DEVNULL, stderr) as (child, _):
            ready = wait_for_start(child, home, diagnostic)
            previous = numbers.cpu(child)
            for seconds in times:
                try:
                    code = child.wait(timeout=max(0, ready + seconds - time.perf_counter()))
                except subprocess.TimeoutExpired:
                    current = numbers.cpu(child)
                    sample = numbers.resident(child)
                    if child.poll() is not None:
                        raise RuntimeError("foreground watcher exited while sampling")
                    yield seconds, {**sample, "cpu_seconds": current - previous}
                    previous = current
                else:
                    raise RuntimeError(f"foreground watcher exited before {seconds:g}s (exit {code})")


def cli_methods(payload, env, cwd, home, numbers):
    prefix = [*payload.command, "--home", home]
    code, help_text, _, _ = command([*prefix, "status", "--help"], env, cwd, numbers)
    if code != 0:
        raise RuntimeError(f"status help exited {code}")
    status = ("status", "--json") if b"--json" in help_text else ()
    code, output, _, _ = command([*payload.command, "--version"], env, cwd, numbers)
    version = code == 0 and bool(VERSION.search(output.decode("utf-8", "replace")))
    return status, version


def folder_bytes(path):
    size = 0
    for folder, dirs, files in path.walk(follow_symlinks=False):
        dirs[:] = [name for name in dirs if not (folder / name).is_junction()]
        for name in files:
            file = folder / name
            if not file.is_symlink() and file.is_file():
                size += file.stat().st_size
    return size


def processor_and_build():
    import winreg

    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
        processor = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    return {"processor": processor, "windows_build": sys.getwindowsversion().build}


def measurements(args, payloads, zips, setups, installed_folders, openings, scratch):
    numbers = ProcessNumbers()
    samples = defaultdict(list)
    notes = {}
    pc = processor_and_build()

    def record(payload, count, metric, unit, value=None, note=""):
        key = (*payload.key, count, metric, unit)
        series = samples[key]
        if value is not None:
            series.append(value)
        notes[key] = note

    for payload in payloads:
        setup = setups.get(payload.key, payload.setup)
        sizes = (("Setup", setup),
                 ("ZIP", zips.get(payload.key)))
        for metric, path in sizes:
            record(payload, None, metric, "bytes", path.stat().st_size if path else None,
                   "" if path else "Artifact unavailable")
        folder = installed_folders.get(payload.key)
        if folder:
            record(payload, None, "Installed folder", "bytes", folder_bytes(folder))
        elif payload.packaged:
            record(payload, None, "Installed payload", "bytes", folder_bytes(payload.installed),
                   "Unpacked payload before first run")
        else:
            record(payload, None, "Installed folder", "bytes", note="Release payload unavailable")

    for count in args.conversations:
        with tempfile.TemporaryDirectory(dir=scratch) as work:
            worlds = {}
            methods = {}
            for index, payload in enumerate(payloads):
                codex = Path(work) / str(index) / "codex"
                fixture(codex, count)
                worlds[payload.key] = codex

            for order in rounds(payloads, args.runs):
                for payload in order:
                    codex = worlds[payload.key]
                    with tempfile.TemporaryDirectory(dir=codex.parent) as fresh:
                        base = Path(fresh)
                        home = base / "home"
                        env = environment(base, codex)
                        prefix = [*payload.command, "--home", home]
                        if payload.key not in methods:
                            methods[payload.key] = cli_methods(payload, env, base, home, numbers)
                        status, version = methods[payload.key]
                        if not status:
                            record(payload, count, "status --json", "ms", note="Option unavailable")
                        if not version:
                            record(payload, count, "--version", "ms", note="Option unavailable")
                        calls = []
                        if status:
                            calls.append(("status --json", [*prefix, *status]))
                        elif payload.legacy:
                            calls.append(("status (text)", [*prefix, "status"]))
                        else:
                            calls.append(("bridge status (JSON)", [*payload.command, "bridge", "--home", home, "status"]))
                        if version:
                            calls.append(("--version", [*payload.command, "--version"]))
                        for metric, argv in calls:
                            code, output, elapsed, _ = command(argv, env, base, numbers)
                            if code or not output.strip():
                                raise RuntimeError(f"{metric} failed (exit {code})")
                            if metric in {"bridge status (JSON)", "status --json"}:
                                answer = json.loads(output)
                                if not isinstance(answer, dict) or answer.get("ok") is False:
                                    raise RuntimeError(f"{metric} returned no successful status")
                            record(payload, count, metric, "ms", elapsed)

                        once = [*payload.command, "--home", base / "once", "run", "--once"]
                        code, _, elapsed, cpu = command(once, env, base, numbers, cpu=True)
                        if not once_completed(code, (base / "once" / "logs" / "auto-resume.log").read_bytes()):
                            raise RuntimeError(f"run --once failed (exit {code})")
                        note = "Guarded tick with no engine"
                        record(payload, count, "run --once", "ms", elapsed, note)
                        record(payload, count, "run --once CPU", "seconds", cpu, note)
                        waiting = base / "waiting"
                        watcher = [*payload.command, "--home", waiting, "run"]
                        for seconds, sample in resident(watcher, env, base, waiting, args.checkpoints, numbers):
                            for metric, value in sample.items():
                                unit = "seconds" if metric == "cpu_seconds" else "bytes" if metric == "private_bytes" else "count"
                                record(payload, count, f"Watcher at {seconds:g}s {metric}", unit, value)

    for order in rounds(payloads, args.runs):
        for payload in order:
            probe = openings.get(payload.key)
            values = (None, None)
            note = ("Shared Dashboard with canned data, private bytes after redraws" if probe else
                    "Opening example not supplied" if payload.release.version.startswith(("v0.6.29", "v0.6.30"))
                    else "No equivalent full-opening probe in this release")
            if probe:
                with tempfile.TemporaryDirectory(dir=scratch) as fresh:
                    base = Path(fresh)
                    env = environment(base, base / "codex")
                    env["CAR_GUI_LOCKED"] = "1"
                    code, output, _, _ = command([probe], env, base, numbers)
                    if code:
                        raise RuntimeError(f"Dashboard opening probe failed (exit {code})")
                    values = opening_numbers(output)
            record(payload, None, "Dashboard first full drawing", "ms", values[0], note)
            record(payload, None, "Dashboard private bytes", "bytes", values[1], note)

    return {"mode": "smoke" if args.smoke else "measurement",
            "rows": [dict(version=v, edition=e, conversations=c, metric=m, unit=u, **pc,
                          **summary(series), note=notes[v, e, c, m, u])
                     for (v, e, c, m, u), series in samples.items()]}


def markdown(report):
    headings = ("Version", "Edition", "Conversations", "Metric", "Unit", "Processor", "Windows build",
                "Runs", "Q1", "Median", "Q3", "Note")
    keys = ("version", "edition", "conversations", "metric", "unit", "processor", "windows_build",
            "n", "p25", "median", "p75", "note")

    def line(values):
        cells = ("—" if value is None else f"{value:.6g}" if isinstance(value, float) else str(value)
                 for value in values)
        return "| " + " | ".join(cell.replace("|", r"\|").replace("\n", " ") for cell in cells) + " |"

    return "\n".join([f"# Release {report['mode']}", "", line(headings), line(["---"] * len(keys)),
                      *(line(row[key] for key in keys) for row in report["rows"]), ""])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", action="append", type=parse_release, required=True,
                        metavar="VERSION,EDITION,DIRECTORY")
    parser.add_argument("--zip", action="append", type=parse_release, default=[], metavar="VERSION,EDITION,FILE")
    parser.add_argument("--setup", action="append", type=parse_release, default=[], metavar="VERSION,EDITION,FILE")
    parser.add_argument("--installed", action="append", type=parse_release, default=[], metavar="VERSION,EDITION,DIRECTORY")
    parser.add_argument("--opening", action="append", type=parse_release, default=[], metavar="VERSION,EDITION,EXE")
    parser.add_argument("--out", type=Path, required=True, help="output base name, without extension")
    parser.add_argument("--runs", type=int, help="repetitions per release and conversation count")
    parser.add_argument("--smoke", action="store_true", help="use small fixtures and short watcher waits")
    args = parser.parse_args(argv)
    args.runs = args.runs if args.runs is not None else (1 if args.smoke else 15)
    if args.runs < (1 if args.smoke else 15):
        parser.error("use at least 15 runs outside smoke mode")
    if os.name != "nt" or MISSING_ENGINE.exists():
        parser.error("requires Windows and an absent test engine")
    if args.opening and (args.smoke or os.environ.get("CAR_GUI_LOCKED") != "1"):
        parser.error("opening examples require the GUI-lock runner and a full measurement")
    args.conversations = (2, 5) if args.smoke else (200, 5000)
    args.checkpoints = (0.25, 1) if args.smoke else (60, 300)

    for path in (TESTS, TESTS / "rustdiff", TESTS.parent / "src"):
        sys.path.append(str(path))
    payloads = [Payload(release, args.smoke) for release in args.release]
    keys = {payload.key for payload in payloads}
    if len(keys) != len(payloads):
        parser.error("each release and edition may be supplied only once")

    def artifacts(entries, suffix=None, basename=None):
        paths = {}
        for release in entries:
            key = release.version, release.edition
            path = release.root.resolve()
            exists = path.is_dir() if suffix is None else path.is_file() and path.suffix.lower() == suffix
            if (key not in keys or key in paths or not exists or is_live_home(path)
                    or (basename is not None and path.name.lower() != basename)):
                parser.error("each artifact must name a matching release and an existing scratch artifact of the expected type")
            paths[key] = path
        return paths

    zips = artifacts(args.zip, ".zip")
    setups = artifacts(args.setup, ".exe")
    installed = artifacts(args.installed)
    openings = artifacts(args.opening, ".exe", "opening.exe")
    outputs = [Path(str(args.out) + suffix) for suffix in (".json", ".md")]
    if any(is_live_home(path) for path in outputs):
        parser.error("write the report outside the real product and Codex homes")
    with tempfile.TemporaryDirectory(prefix="car-measure-") as scratch:
        report = measurements(args, payloads, zips, setups, installed, openings, scratch)
    outputs[0].write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    outputs[1].write_text(markdown(report), encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
