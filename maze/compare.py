"""Recheck saved maze traces and compare every common sample; no simulator imports."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

VERSIONS = ("3.17.0", "4.2.0")
COMMANDS = ("actions", "ctrl")


def require(ok, label):
    if not ok:
        raise ValueError(label)


def trace(out, version, name, meta):
    path = out / version / name
    record = meta["episodes"][name]
    require(hashlib.sha256(path.read_bytes()).hexdigest() == record["sha256"], path)
    with np.load(path, allow_pickle=False) as f:
        data = dict(f)
    n = record["commands"]
    for k, v in data.items():
        require(len(v) == n + (k not in COMMANDS) and np.isfinite(v).all(), (path, k))
    require(np.max(np.abs(data["time"] - np.arange(n + 1) * 0.02)) < 1e-8, path)
    require(data["time"][-1] == record["seconds"], path)
    require(np.max(abs(data["ctrl"])) <= 0.25, path)
    goal = meta["resets"][Path(name).name]["goal"]
    pos = data["xpos"][1:]
    # Match the scalar norm used by the environment, not rounded CSV distances.
    margin = np.array([0.04 - np.linalg.norm(p[:2] - goal) for p in pos])
    fell = pos[:, 2] < (0.3 - 0.1 if Path(name).name.startswith("generated") else 0.2)
    require(not (fell[:-1] | (margin[:-1] > 0)).any() and 0 < n <= 1500, path)
    status = (
        "goal"
        if margin[-1] > 0
        else "fall"
        if fell[-1]
        else "timeout"
        if n == 1500
        else "censored"
    )
    require(
        status == record["outcome"] and 1000 * margin[-1] == record["margin_mm"], path
    )
    if status == "censored":
        require(version == VERSIONS[1] and name.startswith("fixed/"), path)
    q = data["qpos"]
    require(
        np.linalg.norm(np.diff(q[:, 2:4], axis=0), axis=1).sum() == record["travel_m"],
        path,
    )
    require(np.degrees(np.abs(q[:, :2]).max()) == record["peak_axis_deg"], path)
    return data


def quat_angle(a, b):
    a = a / np.linalg.norm(a, axis=1, keepdims=True)
    b = b / np.linalg.norm(b, axis=1, keepdims=True)
    # Chord form avoids acos rounding small rotations to zero.
    plus, minus = np.linalg.norm(a + b, axis=1), np.linalg.norm(a - b, axis=1)
    return 4 * np.arctan2(np.minimum(plus, minus), np.maximum(plus, minus))


def compare(a, b, mode):
    n = min(len(a["actions"]), len(b["actions"]))
    result = {"aligned_commands": n, "aligned_states": n + 1}
    require(a.keys() == b.keys(), "schema")
    for key in (*a, "tilt", "ball_xyz", "ball_quat"):
        command = key in COMMANDS
        limit = n if command else n + 1
        part = {
            "tilt": slice(0, 2),
            "ball_xyz": slice(2, 5),
            "ball_quat": slice(5, 9),
        }.get(key)
        x, y = [
            d[key][:limit] if part is None else d["qpos"][:limit, part] for d in (a, b)
        ]
        require(x.dtype == y.dtype and x.shape == y.shape, key)
        changes = np.flatnonzero((x != y).reshape(limit, -1).any(axis=1))
        result[key + "_first"] = (
            int(changes[0]) + int(command) if len(changes) else None
        )
        result[key + "_unequal"] = len(changes)
        result[key + "_bytes_equal"] = x.tobytes() == y.tobytes()
        if key in ("xpos", "ball_xyz", "tilt", "actions", "ctrl"):
            delta = np.linalg.norm(x.astype(float) - y, axis=1)
            result[key + "_max_l2"] = float(delta.max())
            result[key + "_peak_at"] = (
                int(np.argmax(delta)) + int(command) if delta.max() > 0 else None
            )
        if key == "ball_quat":
            result["ball_angle_max_rad"] = float(quat_angle(x, y).max())
        if key == "time" or (command and mode == "fixed"):
            require(not len(changes) and result[key + "_bytes_equal"], key)
    return result


def rows(out):
    source, target = meta = [
        json.loads((out / v / "verified.json").read_text()) for v in VERSIONS
    ]
    require(
        source["resets"] == target["resets"] and len(source["resets"]) == 16,
        "reset checks",
    )
    expected = {f"{mode}/{s}" for mode in ("native", "fixed") for s in source["resets"]}
    for v, m in zip(VERSIONS, meta):
        require(m["runtime"]["native"] == m["runtime"]["package"] == v, v)
        require(m["episodes"].keys() == expected, v)
        require(
            {str(p.relative_to(out / v)) for p in (out / v).glob("*/*.npz")}
            == expected,
            v,
        )
    for name in source["episodes"]:
        mode, file = name.split("/")
        a, b = [trace(out, v, name, m) for v, m in zip(VERSIONS, meta)]
        left, right = [m["episodes"][name] for m in meta]
        if mode == "fixed":
            require(len(b["actions"]) <= len(a["actions"]), "padded tape")
            if right["outcome"] == "censored":
                require(len(b["actions"]) == len(a["actions"]), "short tape")
        x, y = left["outcome"], right["outcome"]
        delta = (
            right["commands"] - left["commands"] if x == y and x != "censored" else None
        )
        verdict = (
            "censored"
            if y == "censored"
            else "unchanged"
            if x == y
            else "gain"
            if y == "goal"
            else "loss"
            if x == "goal"
            else "changed failure"
        )
        row = dict(
            case=file[:-4],
            mode=mode,
            verdict=verdict,
            delta_commands=delta,
            delta_s=delta * 0.02 if delta is not None else None,
        )
        for label, episode in [("ref", left), ("target", right)]:
            row.update(
                {label + "_" + k: v for k, v in episode.items() if k != "sha256"}
            )
        yield row | compare(a, b, mode)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    pairs = list(rows(args.out))
    with (args.out / "pairs.csv").open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(pairs[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(pairs)
    print(
        len(pairs),
        "pairs;",
        sum(p["aligned_commands"] for p in pairs),
        "commands;",
        sum(p["aligned_states"] for p in pairs),
        "states",
    )
