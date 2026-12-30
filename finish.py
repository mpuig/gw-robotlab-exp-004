"""Illustrate the final shared sample, not interpolated or extended trajectories."""

import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
RUN = ROOT / "maze/results"
CASE = "generated-random-10000-ppo_rand_hint.npz"


def sample(version, mode):
    inventory = json.loads((RUN / version / "verified.json").read_text())
    goal = inventory["resets"][CASE]["goal"]
    with np.load(RUN / version / mode / CASE) as data:
        xy = (data["xpos"][:, :2] - goal) * 1000
        hits = np.flatnonzero(np.linalg.norm(xy, axis=1) < 40)
        if hits.tolist() != [len(xy) - 1]:
            raise ValueError("unexpected terminal condition")
        return xy, data["ctrl"]


def draw():
    series = [
        sample("3.17.0", "native"),
        sample("4.2.0", "fixed"),
        sample("4.2.0", "native"),
    ]
    np.testing.assert_array_equal(series[0][1], series[1][1])
    tick = min(len(xy) - 1 for xy, _ in series)
    if tick != 424:
        raise ValueError("unexpected common prefix")
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 468" role="img" aria-labelledby="title desc">',
        '<title id="title">The same board at command 424 (8.48 seconds)</title>',
        '<desc id="desc">Only the policy running live in 4.2.0 has reached the goal at this sample. Each circle has radius 40 mm.</desc>',
        '<rect width="900" height="468" fill="#f6f5ef"/>',
        '<g font-family="Arial,sans-serif" text-anchor="middle" font-size="24" fill="#191c1a">',
        '<path d="M300 24V444M600 24V444" stroke="#cdd0c7"/>',
    ]
    for i, ((xy, _), label) in enumerate(
        zip(series, ["3.17 · Live", "4.2 · Replay", "4.2 · Live"], strict=True)
    ):
        distance = np.linalg.norm(xy[tick])
        status = "Inside" if distance < 40 else "Outside"
        svg.extend(
            [
                f'<g transform="translate({150 + 300 * i} 0)">',
                f'<text y="43" font-weight="bold">{label}</text>',
                '<circle cy="183" r="106" fill="#e5e9de" stroke="#535b56" stroke-width="2"/>',
                '<path d="M-9 183H9M0 174V192" stroke="#535b56" stroke-width="2"/>',
            ]
        )
        for j in range(tick - 2, tick + 1):
            x, y = xy[j] * 2.65
            color = "#f05a24" if j == tick else "#f6f5ef"
            svg.append(
                f'<circle cx="{x:.4f}" cy="{183 - y:.4f}" r="8" fill="{color}" stroke="#191c1a" stroke-width="2"/>'
            )
        svg.append(
            f'<text y="411">{distance:.2f} mm</text><text y="441" font-weight="bold">{status}</text></g>'
        )
    return "\n".join([*svg, "</g>", "</svg>", ""])


if __name__ == "__main__":
    print(draw(), end="")
