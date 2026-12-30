"""Verify both sets of saved RGB images and export compact, per-frame evidence."""

import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent
VERSIONS = ("3.17.0", "4.2.0")


def check(condition, description):
    if not condition:
        raise ValueError(description)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def compare(root):
    records = [json.loads((root / f"{v}.json").read_text()) for v in VERSIONS]
    expected = {
        f"{case}-{arm}"
        for case in ("S001", "S020", "S042")
        for arm in ("nominal", "wide")
    }
    for r, version in zip(records, VERSIONS, strict=True):
        check(r["mujoco"] == version and set(r["cases"]) == expected, "wrong inventory")
        check(
            r["source_hash"] == sha((ROOT / "graphics.py").read_bytes()),
            "script changed",
        )
        check(r["camera"] == "overview" and r["size"] == [640, 480], "wrong camera")
        for key in [
            "python",
            "numpy",
            "system",
            "backend",
            "GL_VENDOR",
            "GL_VERSION",
            "GL_RENDERER",
        ]:
            check(r[key] == records[0][key], key)
    for case in sorted(expected):
        base = root / case
        sid, arm = case.split("-")
        for record in records:
            c = record["cases"][case]
            check(c["poses_sha256"] == sha((base / "poses.npz").read_bytes()), case)
            check(
                c["capture"]
                == {
                    "events_equal": True,
                    "trace_equal": True,
                    "result_equal": True,
                    "frames": 41,
                },
                case,
            )
            check(
                len(c["fixed_pose"]) == 41
                and len(list((base / record["mujoco"]).glob("*.png"))) == 41,
                case,
            )
        for i, tick in enumerate(range(0, 4001, 100)):
            name = f"{tick:06}.png"
            frames = []
            for record in records:
                with Image.open(base / record["mujoco"] / name) as image:
                    pixels = np.array(image)
                frame = record["cases"][case]["fixed_pose"][i]
                check(
                    frame["tick"] == tick
                    and sha(pixels.tobytes()) == frame["rgb_sha256"],
                    case,
                )
                frames.append(pixels)
            with Image.open(
                ROOT.parent
                / "gw-robotlab-exp-001/runs/exp001-v1/episodes"
                / sid
                / arm
                / "frames"
                / name
            ) as archived:
                np.testing.assert_array_equal(frames[0], np.array(archived))
            delta = np.abs(frames[0].astype(np.int32) - frames[1])
            changed = int(np.count_nonzero(delta.max(axis=2)))
            peak = int(delta.max())
            check(
                changed == frame["changed_pixels"]
                and peak == frame["max_delta"]
                and float(delta.mean()) == frame["mean_abs"],
                case,
            )
            y, x, channel = (
                int(n) for n in np.unravel_index(delta.argmax(), delta.shape)
            )
            yield (
                case,
                tick,
                changed,
                peak,
                int(delta.sum()),
                x,
                y,
                "RGB"[channel],
                *(sha(f.tobytes()) for f in frames),
            )


def main():
    root, out = map(Path, sys.argv[1:])
    rows = list(compare(root))
    out.mkdir(parents=True)
    with (out / "frames.csv").open("x", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "case",
                "tick",
                "changed_pixels",
                "max_channel_delta",
                "sum_abs_rgb",
                "peak_x",
                "peak_y",
                "peak_channel",
                "source_rgb_sha256",
                "target_rgb_sha256",
            ]
        )
        w.writerows(rows)
    for version in VERSIONS:
        data = json.loads((root / f"{version}.json").read_text())
        for case in data["cases"].values():
            del case["fixed_pose"]
        (out / f"{version}.json").write_text(json.dumps(data, indent=2) + "\n")
    print(
        len(rows),
        "frames;",
        sum(row[2] for row in rows),
        "changed pixels;",
        sum(row[3] > 1 for row in rows),
        "frames above one channel level; largest:",
        max(rows, key=lambda r: r[3])[:8],
    )


if __name__ == "__main__":
    main()
