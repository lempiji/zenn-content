import re
import subprocess
import tempfile
from pathlib import Path

PATTERN = re.compile(rb"GC_BYTES=([0-9]{1,20}) CHECKSUM=42\n?")
THRESHOLD = 512 * 1024

def accepts(samples):
    if len(samples) != 3:
        return False
    for rc, out in samples:
        m = PATTERN.fullmatch(out)
        if rc != 0 or not m or not THRESHOLD <= int(m.group(1)) <= 2**64 - 1:
            return False
    return True

def main():
    driver = Path(__file__).resolve().parent / "driver.d"
    try:
        with tempfile.TemporaryDirectory() as temp:
            exe = Path(temp) / "probe"
            build = subprocess.run(
                ["dmd", "-I.", "-od=" + temp, "-of=" + str(exe),
                 str(driver), "workload.d"],
                capture_output=True, timeout=30,
            )
            if build.returncode != 0:
                return 1
            samples = []
            for _ in range(3):
                run = subprocess.run([str(exe)], capture_output=True, timeout=5)
                samples.append((run.returncode, run.stdout))
            return 0 if accepts(samples) else 1
    except (OSError, subprocess.TimeoutExpired):
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
