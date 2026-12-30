"""Check the report and print Markdown without importing either simulator."""

import argparse
import json
from pathlib import Path

from run import CASES, SIDES, summarize, validate_warmups


def table(report):
    if (
        report["source"],
        report["target"],
        report["workers"],
        report["clock"]["monotonic"],
    ) != ("3.17.0", "4.2.0", 1, True):
        raise ValueError("Unexpected experiment")
    lines = [
        "# Paired benchmark",
        "",
        f"{report['cpu']} · {report['os']} · {report['start_utc']}",
        "",
        "Median [min, max] over five pairs. Times in seconds. Ratios are paired 4.2.0 / 3.17.0.",
    ]
    for task, case in CASES.items():
        result = report[task]
        validate_warmups(task, result["warmups"])
        metrics = summarize(task, result["pairs"], 5)
        if metrics != result["metrics"]:
            raise ValueError("Summary differs from raw data")
        lines.extend(
            [
                "",
                f"## {case['case']}",
                "",
                f"Live: {case['verdict']}, {case['commands']} commands, "
                f"{case['episode_steps']} episode steps + {case['settlement_steps']} settlement steps.",
                "",
                "| Metric | 3.17.0 | 4.2.0 | Ratio |",
                "|---|---:|---:|---:|",
            ]
        )
        for key, series in metrics.items():
            cells = []
            for name in (*SIDES, "target_over_source"):
                stats = series["summary"][name]
                cells.append("{median:.5g} [{min:.5g}, {max:.5g}]".format(**stats))
            lines.append(f"| {key} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    print(table(json.loads(parser.parse_args().report.read_text())))
