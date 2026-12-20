"""Ordinary CI checks; no DustMite reduction or historical byte-count assertions."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
def run(args, cwd, timeout=60, expected=0):
    result = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    if result.returncode != expected:
        raise RuntimeError(f"{args}: expected exit {expected}, got {result.returncode}\n{result.stdout}\n{result.stderr}")
    return result.stdout


def check_basic(root):
    basic = root / "basic"
    run(["sh", "../check.sh"], basic / "work")
    source = basic / "work/main.d"
    # Both controls must be rejected; a positive result alone is insufficient.
    for control in ("void main() {}\n", 'static assert(0, "unrelated failure");\n'):
        source.write_text(control, encoding="utf-8")
        run(["sh", "../check.sh"], basic / "work", expected=1)
    print("basic diagnostic and two negative controls: PASS")


def check_application(root):
    application = ROOT / "application-example"
    # Check the full app and improvement, then recheck the published reduced
    # source against the threshold for this run. No DustMite reduction in CI.
    inputs = root / "app-fixtures"
    raw = run([sys.executable, "-B", "verify.py", str(inputs)],
              application, timeout=180)
    print(raw.strip())
    threshold = json.loads(raw)["threshold"]
    if type(threshold) is not int or not 0 < threshold < 2**64:
        raise ValueError("invalid application threshold")
    run([sys.executable, "-B", str(application / "oracle.py"),
         str(inputs / "manifest.json"), str(threshold)],
        application / "reduced", timeout=60)
    print("application functional checks, GC separation and reduced predicate: PASS")


def select_compiler():
    found = shutil.which("dmd")
    if found is None:
        raise RuntimeError("dmd was not found on PATH")
    compiler = os.path.abspath(found)
    os.environ["PATH"] = os.path.dirname(compiler) + os.pathsep + os.environ.get("PATH", os.defpath)
    os.environ["DMD"] = compiler
    return compiler


def main():
    compiler = select_compiler()
    version = run([compiler, "--version"], ROOT)
    if not re.search(r"\bv2\.114\.0\b", version):
        raise RuntimeError(f"expected DMD v2.114.0, got {version!r}")
    print(f"Verified DMD executable: {compiler}")
    with tempfile.TemporaryDirectory(prefix="dustmite-ci-") as temp:
        root = Path(temp)
        for name in ("basic/check.sh", "basic/work/main.d", "work/workload.d", "driver.d", "oracle.py"):
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)
        check_basic(root)
        run([sys.executable, "../oracle.py"], root / "work", timeout=60)
        print("minimal GC predicate (three independent runs): PASS")
        check_application(root)
    print("Runtime checks passed (no reduction run)")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.TimeoutExpired) as error:
        sys.exit(str(error))
