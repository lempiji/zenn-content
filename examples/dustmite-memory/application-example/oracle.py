"""Fixed observer for candidate builds. Exit zero only for the frozen predicate."""
import ctypes
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
import json
from pathlib import Path

from fixtures import write_config

ROOT = Path(__file__).resolve().parent
MEASURE = re.compile(rb"GC_BYTES=([0-9]+)\n")
MEASURED_CASES = ("first", "second")


def adopt_children():
    # Linux: DMD invokes a linker driver. Adopt any orphaned descendants so a
    # candidate-level timeout cannot leave them behind. No separate process group.
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(36, 1, 0, 0, 0) != 0:  # PR_SET_CHILD_SUBREAPER
        raise OSError(ctypes.get_errno(), "PR_SET_CHILD_SUBREAPER")


def drain_children():
    children = Path(f"/proc/self/task/{os.getpid()}/children")
    had_children = False
    end = time.monotonic() + 1.0
    while True:
        try:
            while os.waitpid(-1, os.WNOHANG)[0]:
                pass
        except ChildProcessError:
            return had_children
        pids = [int(p) for p in children.read_text().split()]
        had_children = had_children or bool(pids)
        for pid in pids:
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        if time.monotonic() >= end:
            raise RuntimeError("candidate left a live child")
        time.sleep(0.01)


def run(command, timeout, *, check=False):
    adopt_children()
    try:
        result = subprocess.run(command, capture_output=True, timeout=timeout,
                                check=False, stdin=subprocess.DEVNULL)
    finally:
        if drain_children():
            raise RuntimeError("candidate left orphaned descendants")
    if check and result.returncode:
        raise RuntimeError(result.stderr.decode(errors="replace")[-3000:])
    return result


def build(tree, scratch):
    exe = scratch / "invoice-report"
    sources = sorted(tree.glob("*.d"))
    if not sources or any(p.is_symlink() for p in sources):
        raise ValueError("expected ordinary D source files")
    run([os.environ.get("DMD", "dmd"), "-I" + str(tree), "-I" + str(ROOT),
         "-od=" + str(scratch), "-of=" + str(exe),
         *(str(ROOT / s) for s in ("driver.d", "measurement.d", "invoice_types.d")),
         *(str(p) for p in sources)], 25, check=True)
    return exe


def measure(exe, case, folder):
    cfg = folder / "run.conf"
    output = folder / "report.csv"
    write_config(cfg, case, output)
    proc = run([str(exe), str(cfg)], 8)
    if proc.returncode != case["exit"]:
        raise ValueError(f"exit {proc.returncode}: {proc.stderr[-1200:]!r}")
    expected = case["expected_report"]
    value = None
    if expected is None:
        if output.exists() or proc.stdout:
            raise ValueError("unexpected report or observation")
    else:
        if not output.is_file() or output.read_bytes() != Path(expected).read_bytes():
            raise ValueError("candidate report differs")
        match = MEASURE.fullmatch(proc.stdout)
        if not match:
            raise ValueError("expected one valid GC observation")
        value = int(match[1])
        if not 0 <= value <= 2**64 - 1:
            raise ValueError("invalid observation")
    return value, proc.stderr.decode(errors="replace")


def main():
    try:
        manifest, raw_threshold = sys.argv[1:]
        cases = json.loads(Path(manifest).read_text())
        threshold = int(raw_threshold)
        if not 0 < threshold < 2**64:
            return 1
        with tempfile.TemporaryDirectory(prefix="invoice-candidate-") as temp:
            scratch = Path(temp)
            exe = build(Path.cwd(), scratch)
            for name in MEASURED_CASES:
                folder = scratch / name
                folder.mkdir()
                value, _ = measure(exe, cases[name], folder)
                if value < threshold:
                    return 1
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"rejected: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
