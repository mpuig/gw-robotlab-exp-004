"""Offline checks on the retained EXP-004 traces; requires only NumPy."""

import hashlib
import json
import sys
from itertools import product
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PHASES = "prepare descend close lift transfer lower release retract return hold".split()
DURATIONS = [200, 400, 200, 400, 600, 200, 200, 200, 600, 1001]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(ok, message):
    if not ok:
        raise ValueError(message)


def first(mask):
    indices = np.flatnonzero(mask)
    return int(indices[0]) if indices.size else None


def qualified(ok, intervals):
    windows = np.lib.stride_tricks.sliding_window_view(ok, intervals + 1)
    i = first(windows.all(axis=1))
    return None if i is None else i + intervals


def trace(folder, report, key):
    row = report["cases"][key]
    path = folder / f"{key}.npz"
    check(sha(path) == row["trace_sha256"], str(path))
    with np.load(path) as data:
        a = dict(data)
    # Read using each engine's own field order, verified at every tick during capture.
    model = report["model"]
    start = 0
    for k in sorted(model["flags"], key=model["flags"].get):
        size = model["schema"]["fields"][k]
        if size:
            a[k] = a["states"][:, start : start + size]
            start += size
    check(a.pop("states").shape == (4001, start), "state length")
    np.testing.assert_array_equal(a["ticks"], np.arange(4001))
    np.testing.assert_array_equal(a["action_ticks"], np.arange(0, 4000, 5))
    np.testing.assert_array_equal(a["phase"], np.repeat(PHASES, DURATIONS))
    np.testing.assert_array_equal(a["mjSTATE_CTRL"][1:], a["actions"].repeat(5, axis=0))
    np.testing.assert_allclose(
        a["mjSTATE_TIME"][:, 0], 0.5 + 0.002 * a["ticks"], rtol=0, atol=1e-8
    )
    return a


def audit(a, row):
    # Independent reconstruction from trace only, using the fixed, axis-aligned bin.
    q = a["block_quat"][:, None, :]
    corners = np.array(list(product((-1, 1), repeat=3))) * [0.012, 0.015, 0.015]
    v = q[:, :, 1:]
    rotated = corners + 2 * np.cross(v, np.cross(v, corners) + q[:, :, :1] * corners)
    local = rotated + a["block_pos"][:, None, :] - [0, 0.12, 0.035]
    inside = (np.abs(local) <= np.array([0.06, 0.05, 0.03]) + 0.0001).all(axis=(1, 2))
    np.testing.assert_array_equal(inside, a["inside"])
    transitions = [
        ["enter" if inside[k] else "exit", int(k)]
        for k in np.flatnonzero(np.diff(inside, prepend=False))
    ]
    r = row["result"]
    gap = 0.052 if r["controller"] == "wide" else 0.040
    parked = (
        (a["phase"] == "hold")
        & (abs(a["opening"] - gap) <= 0.001)
        & (np.abs(a["mjSTATE_QVEL"][:, :5]).max(axis=1) <= 0.01)
        & (np.abs(a["tcp"] - [0, -0.12, 0.14]).max(axis=1) <= 0.002)
    )
    m, d = qualified(parked, 50), qualified(inside, 500)
    events = [[e["type"], e["tick"]] for e in row["events"]]
    check(
        transitions == [e for e in events if e[0] in ("enter", "exit")], "transitions"
    )
    for tick, flag, event, time in [
        (m, "M", "motion_completed", "motion_s"),
        (d, "D", "verified_delivery", "delivery_s"),
    ]:
        check(
            r[flag] == (tick is not None)
            and r[time] == (None if tick is None else tick * 0.002),
            flag,
        )
        check(
            [t for kind, t in events if kind == event]
            == ([] if tick is None else [tick]),
            event,
        )
    label = ("completed" if m is not None else "incomplete") + (
        "_delivered" if d is not None else "_missed"
    )
    check(label == r["classification"], "classification")
    lift = a["phase"] == "lift"
    check(
        a["bilateral"][lift].sum() == r["bilateral_lift_ticks"]
        and a["block_pos"][lift, 2].max() == r["lift_peak_m"],
        "lift",
    )
    return dict(
        M=r["M"],
        D=r["D"],
        classification=label,
        M_tick=m,
        D_tick=d,
        transitions=transitions,
        bilateral_lift_ticks=r["bilateral_lift_ticks"],
        lift_peak_m=r["lift_peak_m"],
    )


def difference(a, b):
    check(a.keys() == b.keys(), "shared active fields")
    for k in ("actions", "action_ticks", "ticks", "mjSTATE_CTRL", "phase"):
        np.testing.assert_array_equal(a[k], b[k])
    ticks = {}
    for k in a:
        idx = first((a[k] != b[k]).reshape(len(a[k]), -1).any(axis=1))
        ticks[k] = (
            int(a["action_ticks"][idx]) if k == "actions" and idx is not None else idx
        )
    pos = np.linalg.norm(a["block_pos"] - b["block_pos"], axis=1)
    q, r = a["block_quat"], b["block_quat"]
    # Same sign-invariant diagnostic as the two original replays.
    angle = 2 * np.arccos(np.clip(abs((q * r).sum(axis=1)), 0, 1))
    active = [k for k in a if k.startswith("mjSTATE_")]
    return dict(
        first_unequal_tick=ticks,
        first_state_tick=min(
            (ticks[k] for k in active if ticks[k] is not None), default=None
        ),
        max_abs_component={
            k: float(abs(a[k] - b[k]).max()) for k in active + ["opening"]
        },
        max_tcp_m=float(np.linalg.norm(a["tcp"] - b["tcp"], axis=1).max()),
        max_position_m=float(pos.max()),
        position_peak_tick=int(pos.argmax()),
        first_position_over_tick=first(pos > 1e-5),
        max_angle_rad=float(angle.max()),
        angle_peak_tick=int(angle.argmax()),
        first_angle_over_tick=first(angle > 0.0001),
        first_pose_over_tick=first((pos > 1e-5) | (angle > 0.0001)),
    )


def events(a, b):
    same = [e["type"] for e in a] == [e["type"] for e in b]
    deltas = (
        [y["tick"] - x["tick"] for x, y in zip(a, b, strict=True)] if same else None
    )
    return dict(
        counts=[len(a), len(b)],
        same_ordered_types=same,
        tick_deltas=deltas,
        flagged=not same or any(abs(i) > 1 for i in deltas),
    )


def compare(root):
    summary = dict(cases={}, settlement={}, start_effect={}, model_changes={})
    for task, n in [("001", 12), ("003", 9)]:
        folders = [root / f"{task}-{stage}" for stage in ("source", "target")]
        src, dst = [
            json.loads((folder / "report.json").read_text()) for folder in folders
        ]
        check(
            src["cases"].keys() == dst["cases"].keys() and len(src["cases"]) == n,
            "roster",
        )
        check(
            src["inputs"] == dst["inputs"]
            and not src["warnings"]
            and not dst["warnings"],
            "inputs or warnings",
        )
        for section in ("options", "arrays"):
            a, b = src["model"][section], dst["model"][section]
            summary["model_changes"][f"{task}-{section}"] = {
                k: [a.get(k), b.get(k)]
                for k in sorted(a.keys() | b.keys())
                if a.get(k) != b.get(k)
            }
        for sid, settled in src["settlement"].items():
            target = dst["settlement"][sid]
            summary["settlement"][sid] = {
                k: (np.array(target[k]) - settled[k]).tolist()
                for k in ("time", "qpos", "qvel", "warmstart")
            }
        for key, x in src["cases"].items():
            y = dst["cases"][key]
            a, b = trace(folders[0], src, key), trace(folders[1], dst, key)
            check(
                x["array_sha256"]["actions"] == y["array_sha256"]["actions"],
                "command bytes",
            )
            left, right = audit(a, x), audit(b, y)
            delta = {
                k: right[k] - left[k]
                for k in ("M_tick", "D_tick")
                if left[k] is not None and right[k] is not None
            }
            pair = dict(
                source=left,
                target=right,
                shared_delta_ticks=delta,
                events=events(x["events"], y["events"]),
                **difference(a, b),
            )
            summary["cases"][f"{task}-{key}"] = pair
            if key.startswith("native"):
                other = key.replace("native", "common")
                check(
                    x["array_sha256"] == src["cases"][other]["array_sha256"],
                    "source starts",
                )
                summary["start_effect"][key] = difference(
                    trace(folders[1], dst, other), b
                )
            if key.endswith("REPLAY"):
                for data in (src, dst):
                    check(
                        data["cases"][key]["array_sha256"]
                        == data["cases"][key.replace("REPLAY", "BASELINE")][
                            "array_sha256"
                        ],
                        "replay vs live",
                    )
    return summary


if __name__ == "__main__":
    root = (HERE / sys.argv[1]).resolve()
    check(root.parent == HERE, "output directory")
    result = compare(root)
    path = root / "comparison.json"
    if path.exists():
        check(json.loads(path.read_text()) == result, "changed comparison")
    else:
        with path.open("x") as f:
            json.dump(result, f, indent=2, allow_nan=False)
            f.write("\n")
    for name, p in result["cases"].items():
        print(
            name,
            p["first_state_tick"],
            p["first_unequal_tick"]["block_pos"],
            p["first_unequal_tick"]["block_quat"],
            f"{p['max_position_m'] * 1e6:.6g}",
            f"{p['max_angle_rad']:.6g}",
            p["first_position_over_tick"],
            p["first_angle_over_tick"],
            p["events"]["flagged"],
        )
