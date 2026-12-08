#!/usr/bin/env python3
"""
Summarises the JMeter .jtl result files into one comparison table.

JMeter's own HTML dashboard reports each scenario in isolation. The question
the project actually needs answered is how the scenarios compare -- what
happens to the 95th percentile as concurrency rises -- so this reads the raw
results and puts them side by side.

Every figure is computed from the recorded samples. Nothing is estimated, and
a scenario that was not run simply does not appear.

    python3 jmeter/summarise.py
"""

import csv
import json
import pathlib
import statistics
import sys

RESULTS_DIR = pathlib.Path(__file__).parent / "results"
REPORT_DIR = pathlib.Path(__file__).parent.parent / "reports" / "jmeter"

SCENARIO_ORDER = ["baseline", "low", "moderate", "concurrent"]


def percentile(sorted_values: list[float], fraction: float) -> float:
    """Nearest-rank percentile, which is what JMeter's dashboard reports."""
    if not sorted_values:
        return 0.0
    rank = max(1, min(len(sorted_values), int(round(fraction * len(sorted_values) + 0.5))))
    return sorted_values[rank - 1]


def read_jtl(path: pathlib.Path) -> dict:
    """Reads one .jtl into per-label and overall statistics."""
    elapsed_all: list[int] = []
    per_label: dict[str, list[int]] = {}
    failures = 0
    total = 0
    first_start = None
    last_end = None

    with path.open(newline="", encoding="utf-8", errors="replace") as handle:
        for row in csv.DictReader(handle):
            try:
                elapsed = int(row["elapsed"])
                start = int(row["timeStamp"])
            except (KeyError, ValueError):
                continue

            total += 1
            elapsed_all.append(elapsed)
            per_label.setdefault(row.get("label", "?"), []).append(elapsed)

            if row.get("success", "true").lower() != "true":
                failures += 1

            first_start = start if first_start is None else min(first_start, start)
            end = start + elapsed
            last_end = end if last_end is None else max(last_end, end)

    if total == 0:
        raise ValueError(f"{path.name} holds no samples")

    window_seconds = max((last_end - first_start) / 1000.0, 0.001)
    ordered = sorted(elapsed_all)

    def stats_for(values: list[int]) -> dict:
        ranked = sorted(values)
        return {
            "samples": len(ranked),
            "min": ranked[0],
            "max": ranked[-1],
            "mean": round(statistics.fmean(ranked), 2),
            "median": round(percentile(ranked, 0.50), 2),
            "p90": round(percentile(ranked, 0.90), 2),
            "p95": round(percentile(ranked, 0.95), 2),
            "p99": round(percentile(ranked, 0.99), 2),
        }

    summary = stats_for(elapsed_all)
    summary.update(
        {
            "errors": failures,
            "errorPercent": round(100.0 * failures / total, 3),
            "durationSeconds": round(window_seconds, 2),
            "throughputPerSecond": round(total / window_seconds, 2),
            "byRequest": {label: stats_for(values) for label, values in sorted(per_label.items())},
        }
    )
    return summary


def main() -> int:
    if not RESULTS_DIR.is_dir():
        print(f"No results directory at {RESULTS_DIR}", file=sys.stderr)
        return 1

    found = {}
    for name in SCENARIO_ORDER:
        path = RESULTS_DIR / f"{name}.jtl"
        if path.is_file() and path.stat().st_size > 0:
            try:
                found[name] = read_jtl(path)
            except ValueError as error:
                print(f"  skipping {name}: {error}", file=sys.stderr)

    if not found:
        print("No .jtl results to summarise. Run ./scripts/run-jmeter.sh first.", file=sys.stderr)
        return 1

    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    header = (
        f"{'Scenario':<12}{'Samples':>9}{'Err%':>7}{'Min':>7}{'Mean':>8}"
        f"{'Median':>8}{'p90':>7}{'p95':>7}{'p99':>7}{'Max':>8}{'Req/s':>9}"
    )
    lines = [
        "AG GRID FRAMEWORK -- JMETER PERFORMANCE SUMMARY",
        "",
        "Target : local AG Grid harness (local-app/), 127.0.0.1",
        "Scope  : HTTP response time only. Browser-side grid rendering is NOT",
        "         measured here; see documentation/JMETER_IMPLEMENTATION.md.",
        "Caveat : these numbers describe a single-process Python server on this",
        "         machine. They are NOT AG Grid's production performance.",
        "",
        "All times in milliseconds.",
        "",
        header,
        "-" * len(header),
    ]

    for name, s in found.items():
        lines.append(
            f"{name:<12}{s['samples']:>9}{s['errorPercent']:>7.2f}{s['min']:>7}"
            f"{s['mean']:>8.1f}{s['median']:>8.1f}{s['p90']:>7.1f}{s['p95']:>7.1f}"
            f"{s['p99']:>7.1f}{s['max']:>8}{s['throughputPerSecond']:>9.1f}"
        )

    lines += ["", "PER-REQUEST BREAKDOWN", "-" * len(header)]
    for name, s in found.items():
        lines.append(f"{name}:")
        for label, r in s["byRequest"].items():
            lines.append(
                f"    {label:<34}{r['samples']:>7} samples  "
                f"mean {r['mean']:>8.1f}  p95 {r['p95']:>8.1f}  max {r['max']:>7}"
            )

    text = "\n".join(lines) + "\n"
    (REPORT_DIR / "performance-summary.txt").write_text(text, encoding="utf-8")
    (REPORT_DIR / "performance-summary.json").write_text(
        json.dumps({"module": "jmeter", "target": "local-harness", "scenarios": found}, indent=2)
        + "\n",
        encoding="utf-8",
    )

    print(text)
    print(f"Written: {REPORT_DIR / 'performance-summary.txt'}")
    print(f"Written: {REPORT_DIR / 'performance-summary.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
