"""Validate complete app and improvement before freezing the reduction rule."""
import argparse
import json
import tempfile
from pathlib import Path

from fixtures import prepare, write_csv
from oracle import MEASURED_CASES, build, measure

ROOT = Path(__file__).resolve().parent


def audit(tree, cases, scratch, full=True):
    exe = build(tree, scratch)
    results = {}
    for name in cases if full else MEASURED_CASES:
        count = 3 if name in MEASURED_CASES else 1
        samples = []
        for i in range(count):
            folder = scratch / f"{name}-{i}"
            folder.mkdir()
            value, log = measure(exe, cases[name], folder)
            if full:
                if cases[name]["dry_run"] and "dry-run:" not in log:
                    raise ValueError("dry-run plan missing")
                if cases[name]["exit"] and "invoice-report:" not in log:
                    raise ValueError("failure diagnostic missing")
                if name in ("second", "small_detail") and not all(
                        marker in log for marker in ("reading invoices:", "building ", "wrote ")):
                    raise ValueError("verbose path not shown")
            samples.append(value)
        results[name] = samples
    return results


def check(tree, cases, full):
    with tempfile.TemporaryDirectory(prefix="invoice-verify-") as temp:
        return audit(tree, cases, Path(temp), full)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("inputs", type=Path)
    parser.add_argument("--candidate", type=Path)
    args = parser.parse_args()
    manifest = args.inputs / "manifest.json"
    if args.candidate:
        cases = json.loads(manifest.read_text())
        result = check(args.candidate.resolve(), cases, False)
    else:
        cases = prepare(args.inputs)
        # Extra original/improved control only: encounter B before A, but output A first.
        special = args.inputs / "inputs" / "reverse-category.csv"
        expected = args.inputs / "expected" / "reverse-category.csv"
        write_csv(special, ("category", "quantity", "unit_price", "cancelled"),
                  [("B", 2, 100, 0), ("B", 3, 10, 0), ("A", 4, 25, 0)])
        write_csv(expected, ("category", "count", "total", "largest"),
                  [("A", 1, 100, 100), ("B", 2, 230, 200)])
        cases["category_reverse_control"] = {
            **cases["small_category"], "input": str(special), "expected_report": str(expected)}
        original = check(ROOT / "work", cases, True)
        improved = check(ROOT / "improved", cases, True)
        high = min(n for case in MEASURED_CASES for n in original[case])
        low = max(n for case in MEASURED_CASES for n in improved[case])
        if high <= low:
            raise ValueError(f"unseparated allocation: {high=} <= {low=}")
        result = {"original": original, "improved": improved, "H": high, "L": low,
                  "threshold": low + (high-low)//2 + 1}
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    raise SystemExit(main())
