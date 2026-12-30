"""Plot sampled distances from the full run, not interpolated ball positions."""

import csv
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CASE = "generated-random-10030-ppo_rand_hint"
TABLE = ROOT / "evidence/arrival.csv"
LINES = [
    ("ref_native", "3.17 live", "#202932"),
    ("target_fixed", "4.2 replay", "#af430c"),
    ("target_native", "4.2 live", "#036b79"),
]


def extract(raw):
    import numpy as np

    name = CASE + ".npz"
    with (ROOT / "full-maze/results/hashes.csv").open() as f:
        row = next(r for r in csv.DictReader(f) if r["case"] == CASE)
    series = []
    for key, _, _ in LINES:
        side, mode = key.split("_")
        folder = raw / ("3.17.0" if side == "ref" else "4.2.0")
        reset = json.loads((folder / "verified.json").read_text())["resets"][name]
        path = folder / mode / name
        if (
            hashlib.sha256(path.read_bytes()).hexdigest() != row[key]
            or hashlib.sha256(json.dumps(reset, sort_keys=True).encode()).hexdigest()
            != row["reset"]
        ):
            raise ValueError(key)
        with np.load(path) as data:
            series.append(
                np.linalg.norm(data["xpos"][:, :2] - reset["goal"], axis=1) * 1000
            )
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["command", *[k for k, _, _ in LINES]])
    for i in range(1501):
        out.writerow([i, *[a[i] if i < len(a) else "" for a in series]])


def draw():
    with TABLE.open() as f:
        rows = list(csv.DictReader(f))
    print("""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 720 364" font-family="sans-serif" font-size="17" fill="#202932">
<title>Distance to goal, randomized start 10030</title>
<desc>Replay enters the goal on command 448, the original policy on 450. Live on 4.2, the ball stays outside and times out.</desc>
<rect width="720" height="364" fill="#faf9f5"/>
<text x="26" y="34" font-weight="bold">Horizontal distance to goal (mm)</text>
<rect x="67" y="257" width="420" height="35" fill="#dcece1"/>""")
    for mm in (40, 50, 60):
        y = 257 - (mm - 40) * 7
        print(
            f'<path d="M67 {y}H487" stroke="#979e9e"/><text x="29" y="{y + 6}">{mm}</text>'
        )
    for i in range(430, 451, 5):
        print(
            f'<text x="{67 + 21 * (i - 430)}" y="315" text-anchor="middle">{i}</text>'
        )
    print(
        '<text x="277" y="345" text-anchor="middle">Command</text><text x="79" y="281">Goal: under 40 mm</text>'
    )
    for (key, label, color), end, dy in zip(
        LINES, (450, 448, 1500), (27, -28, 0), strict=True
    ):
        values = [float(r[key]) for r in rows if r[key]]
        if (
            len(values) != end + 1
            or min(values[:-1]) < 40
            or (values[-1] < 40) != (end < 1500)
        ):
            raise ValueError(key)
        pts = [
            (67 + 21 * (i - 430), 257 - (v - 40) * 7)
            for i, v in enumerate(values)
            if 430 <= i <= 450
        ]
        x, y = pts[-1]
        coords = " ".join(f"{a},{b:.2f}" for a, b in pts)
        print(
            f'<g fill="{color}"><polyline points="{coords}" stroke="{color}" stroke-width="2" fill="none"/>'
        )
        for a, b in pts:
            print(f'<circle cx="{a}" cy="{b:.2f}" r="3"/>')
        print(
            f'<path d="M{x} {y:.2f}l20 {dy}H542" fill="none" stroke="{color}"/><text x="550" y="{y + dy + 6:.2f}">{label}</text></g>'
        )
    print("</svg>")


if __name__ == "__main__":
    if len(sys.argv) == 2:
        extract(Path(sys.argv[1]))
    else:
        draw()
