"""Independently check saved PNGs and export a portable RGB comparison table."""

import argparse
import csv
import hashlib
import json
import statistics
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT.parent / "gw-robotlab-exp-001/runs/exp001-v1/episodes"
VERSIONS = ("3.17.0", "4.2.0")
CASES = [f"S{i:03}-{arm}" for i in range(1, 101) for arm in ("nominal", "wide")]
TICKS = range(0, 4001, 100)
HEADER = [
    "case",
    "tick",
    "changed_pixels",
    "max_channel_delta",
    "sum_abs_rgb",
    "source_rgb_sha256",
    "target_rgb_sha256",
]


def check(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    with Image.open(path) as image:
        check(image.mode == "RGB" and image.size == (640, 480), path)
        return np.array(image)


def audit(root, reports):
    for v, r in zip(VERSIONS, reports, strict=True):
        check(r["version"] == v and set(r["cases"]) == set(CASES), v)
        check(
            r["inputs"] == reports[0]["inputs"]
            and r["context"] == reports[0]["context"],
            "unmatched runs",
        )
        for p in ("full_camera.py", "graphics.py"):
            check(digest((ROOT / p).read_bytes()) == r["inputs"][p], p)
    rows = []
    for case in CASES:
        folder = root / case
        sid, arm = case.split("-")
        poses = digest((folder / "poses.npz").read_bytes())
        for r in reports:
            record = r["cases"][case]
            check(record["poses_sha256"] == poses, case)
            check(
                record["capture"]
                == {
                    "trace_equal": True,
                    "events_equal": True,
                    "result_equal": True,
                    "frames": 41,
                },
                case,
            )
            check(
                len(record["fixed_pose"])
                == len(TICKS)
                == len(list((folder / r["version"]).glob("*.png"))),
                case,
            )
        for i, tick in enumerate(TICKS):
            name = f"{tick:06}.png"
            archived = read(ARCHIVE / sid / arm / "frames" / name)
            hashes = []
            for r in reports:
                frame = r["cases"][case]["fixed_pose"][i]
                image = read(folder / r["version"] / name)
                sha = digest(image.tobytes())
                check(frame["tick"] == tick and frame["rgb_sha256"] == sha, case)
                hashes.append(sha)
                delta = np.abs(image.astype(np.int16) - archived)
                count = int(np.count_nonzero(delta.max(axis=2)))
                peak = int(delta.max())
                check(
                    (count, peak, float(delta.mean()))
                    == (frame["changed_pixels"], frame["max_delta"], frame["mean_abs"]),
                    case,
                )
                if r["version"] == VERSIONS[0]:
                    check(count == 0, "reference different from original")
            rows.append([case, tick, count, peak, int(delta.sum()), *hashes])
    return rows


def summarize(rows):
    with (ROOT / "evidence/render/frames.csv").open() as f:
        pilot = {
            (r["case"], int(r["tick"])): [r[k] for k in HEADER]
            for r in csv.DictReader(f)
        }
    check(len(pilot) == 246, "pilot inventory")
    counts = []
    peaks = []
    keys = ((case, tick) for case in CASES for tick in TICKS)
    for (case, tick), row in zip(keys, rows, strict=True):
        check(row[:2] == [case, tick], row)
        n, peak, total = row[2:5]
        check(
            0 <= n <= 640 * 480
            and 0 <= peak <= 255
            and max(n, peak) <= total <= n * 3 * peak,
            row,
        )
        check((n == 0) == (row[5] == row[6]) == (peak == 0), row)
        if (case, tick) in pilot:
            check(list(map(str, row)) == pilot.pop((case, tick)), "pilot mismatch")
        counts.append(n)
        peaks.append(peak)
    check(not pilot, "missing pilot rows")
    return {
        "paired_frames": len(counts),
        "unchanged_frames": counts.count(0),
        "changed_pixels": sum(counts),
        "pixel_denominator": len(counts) * 480 * 640,
        "min": min(counts),
        "median": statistics.median(counts),
        "max": max(counts),
        "frames_above_one_level": sum(p > 1 for p in peaks),
        "peak_channel_delta": max(peaks),
        "pilot_matches": 246,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--archive",
        type=Path,
        help="Check the raw images and write a new export. Omit to verify an existing table.",
    )
    args = parser.parse_args()
    table = args.output / "frames.csv"
    manifest = args.output / "summary.json"
    if args.archive:
        reports = [
            json.loads((args.archive / f"{v}.json").read_text()) for v in VERSIONS
        ]
        rows = audit(args.archive, reports)
        summary = summarize(rows)
        args.output.mkdir(parents=True)
        with table.open("x", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(HEADER)
            w.writerows(rows)
        manifest.write_text(
            json.dumps(
                {
                    "summary": summary,
                    "table_sha256": digest(table.read_bytes()),
                    "context": reports[0]["context"],
                    "inputs": reports[0]["inputs"],
                    "identical_capture_pairs_per_engine": len(CASES),
                    "versions": VERSIONS,
                },
                indent=2,
            )
            + "\n"
        )
    else:
        meta = json.loads(manifest.read_text())
        check(meta["table_sha256"] == digest(table.read_bytes()), "table hash")
        with table.open() as f:
            reader = csv.reader(f)
            check(next(reader) == HEADER, "header")
            rows = [[r[0], *map(int, r[1:5]), *r[5:]] for r in reader]
        summary = summarize(rows)
        check(summary == meta["summary"], "incorrect summary")
    print(summary)


if __name__ == "__main__":
    main()
