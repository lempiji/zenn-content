"""Generate fixed, deterministic inputs and independently computed expected reports.

Run once OUTSIDE the DustMite target. No D compiler or third-party package is
required. The generated manifest is the input contract, not measured GC data.
"""
import argparse
import csv
import json
from pathlib import Path

HEADER = ("category", "quantity", "unit_price", "cancelled")
SMALL = [("A", 2, 100, 0), ("B", 1, 50, 1), ("A", 3, 10, 0),
         ("B", 4, 25, 0), ("C", 1, 7, 1)]


def rows_for(n, offset):
    for i in range(offset, offset + n):
        yield ("ABC"[i % 3], i % 7 + 1, 100 + i % 101, int(i % 5 == 0))


def reference(rows):
    count = total = largest = 0
    amounts = []
    groups = {}
    for category, quantity, price, cancelled in rows:
        if cancelled:
            continue
        amount = quantity * price
        count += 1
        total += amount
        largest = max(largest, amount)
        amounts.append(amount)
        c, t, m = groups.get(category, (0, 0, 0))
        groups[category] = (c + 1, t + amount, max(m, amount))
    return (count, total, largest), amounts, groups


def write_csv(path, header, rows):
    with path.open("x", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def write_config(path, case, output):
    """Create a fresh config for one invocation; never overwrite an old report."""
    path, output = Path(path).resolve(), Path(output).resolve()
    source = Path(case["input"]).resolve(strict=True)
    if output.exists() or output == source or path == output:
        raise ValueError("output must be a fresh path")
    values = {"input": str(source), "output": str(output), "kind": case["kind"],
              "verbose": str(case["verbose"]).lower(),
              "dry_run": str(case["dry_run"]).lower()}
    if any("\n" in v or "\r" in v for v in values.values()):
        raise ValueError("invalid config value")
    with path.open("x", encoding="utf-8", newline="\n") as f:
        for key, value in values.items():
            f.write(f"{key}={value}\n")


def prepare(root):
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=False)
    data = root / "inputs"
    expected = root / "expected"
    data.mkdir()
    expected.mkdir()
    refs = {}
    for name, rows in (("first", rows_for(131072, 0)),
                       ("second", rows_for(98304, 17)),
                       ("small", iter(SMALL)), ("empty", iter(()))):
        rows = list(rows)
        write_csv(data / f"{name}.csv", HEADER, rows)
        refs[name] = reference(rows)
    (data / "malformed.csv").write_text(
        "category,quantity,unit_price,cancelled\nA,invalid,100,0\n", encoding="utf-8")
    cases = {}
    for name, dataset, kind, verbose, dry, rc in (
        ("first", "first", "summary", False, False, 0),
        ("second", "second", "summary", True, False, 0),
        ("small_summary", "small", "summary", False, False, 0),
        ("small_detail", "small", "detail", True, False, 0),
        ("small_category", "small", "category", False, False, 0),
        ("empty_summary", "empty", "summary", False, False, 0),
        ("dry_run", "small", "summary", True, True, 0),
        ("malformed", "malformed", "summary", False, False, 2),
    ):
        target = None
        summary = None
        if rc == 0 and not dry:
            summary, amounts, groups = refs[dataset]
            target = expected / f"{name}.csv"
            if kind == "summary":
                write_csv(target, ("count", "total", "largest"), [summary])
            elif kind == "detail":
                write_csv(target, ("amount",), ((x,) for x in amounts))
            else:
                write_csv(target, ("category", "count", "total", "largest"),
                          ((k, *groups[k]) for k in sorted(groups)))
        cases[name] = {"input": str(data / f"{dataset}.csv"), "kind": kind,
                       "verbose": verbose, "dry_run": dry, "exit": rc,
                       "expected_report": str(target) if target else None,
                       "summary": list(summary) if kind == "summary" and summary is not None else None}
    (root / "manifest.json").write_text(json.dumps(cases, indent=2) + "\n", encoding="utf-8")
    return cases


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="new directory outside the reduction target")
    args = parser.parse_args()
    prepare(args.root)
