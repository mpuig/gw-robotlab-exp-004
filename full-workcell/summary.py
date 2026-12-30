"""Recompute the published summary from cases.csv alone (standard library)."""

import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
COUNTS = {
    "001-native-official": 100,
    "001-shared-official": 100,
    "003-shared-known": 3,
    "003-shared-local": 30,
    "003-shared-held_out": 400,
    "003-shared-diagnostic": 3,
}
STAGES = ("source", "target")
FLAGS = ("M", "D")


def require(ok, why):
    if not ok:
        raise ValueError(why)


def arms(group):
    if group.startswith("001"):
        return ("nominal", "wide")
    return ("REPLAY",) if group.endswith("diagnostic") else ("BASELINE", "CANDIDATE")


def transition(a, b):
    return {
        ("True", "True"): "both",
        ("True", "False"): "loss",
        ("False", "True"): "gain",
        ("False", "False"): "neither",
    }[a, b]


def validate(row):
    for stage in STAGES:
        for flag in FLAGS:
            k = stage + "_" + flag
            t = row[k + "_tick"]
            require(
                row[k] == str(bool(t)) and (not t or 0 <= int(t) <= 4000), "flag / time"
            )
        label = ("completed" if row[stage + "_M"] == "True" else "incomplete") + (
            "_delivered" if row[stage + "_D"] == "True" else "_missed"
        )
        require(label == row[stage + "_classification"], "classification")
    for flag in FLAGS:
        x, y = (row[s + "_" + flag + "_tick"] for s in STAGES)
        require(
            row[flag + "_delta_ticks"] == (str(int(y) - int(x)) if x and y else ""),
            "shared delta",
        )
    for k, unit, threshold in [("position", "m", 1e-5), ("angle", "rad", 1e-4)]:
        require(
            (float(row[f"max_{k}_{unit}"]) > threshold)
            == bool(row[f"first_{k}_over_tick"]),
            "pose flag",
        )
    shift = row["max_abs_event_shift"]
    require(
        row["same_event_types"] == str(bool(shift))
        and row["event_flag"] == str(not shift or int(shift) > 1),
        "event flag",
    )


def counts(values):
    c = Counter(values)
    return {k: c[k] for k in ("both", "gain", "loss", "neither")}


def peak(rows, k):
    row = max(rows, key=lambda r: float(r[k]))
    return dict(id=row["id"], arm=row["arm"], value=float(row[k]))


def summarize_group(group, rows):
    by_id = defaultdict(dict)
    for r in rows:
        require(r["arm"] not in by_id[r["id"]], "duplicate arm")
        by_id[r["id"]][r["arm"]] = r
    require(
        len(by_id) == COUNTS[group]
        and all(
            set(x) == set(arms(group))
            and len({r["offset_mm"] for r in x.values()}) == 1
            for x in by_id.values()
        ),
        "coverage",
    )
    out = dict(
        rows=len(rows),
        by_arm={},
        controller_contrast={},
        contrast_changes=[],
        classification_changes=[],
        event_type_changes=[],
        event_shifts=[],
        event_flags=[],
        pose_flags=[],
    )
    for arm in arms(group):
        subset = [x[arm] for x in by_id.values()]
        out["by_arm"][arm] = {}
        for flag in FLAGS:
            deltas = Counter(
                r[flag + "_delta_ticks"] for r in subset if r[flag + "_delta_ticks"]
            )
            out["by_arm"][arm][flag] = dict(
                **counts(
                    transition(r["source_" + flag], r["target_" + flag]) for r in subset
                ),
                shared_delta_ticks=dict(deltas),
            )
    if len(arms(group)) == 2:
        a, b = arms(group)
        for flag in FLAGS:
            changes = {
                s: {
                    sid: transition(x[a][s + "_" + flag], x[b][s + "_" + flag])
                    for sid, x in by_id.items()
                }
                for s in STAGES
            }
            out["controller_contrast"][flag] = {
                s: counts(changes[s].values()) for s in STAGES
            }
            out["contrast_changes"].extend(
                [sid, flag, changes["source"][sid], changes["target"][sid]]
                for sid in by_id
                if changes["source"][sid] != changes["target"][sid]
            )
    for r in rows:
        key = r["id"] + "-" + r["arm"]
        if r["source_classification"] != r["target_classification"]:
            out["classification_changes"].append(key)
        if r["same_event_types"] == "False":
            out["event_type_changes"].append(key)
        elif int(r["max_abs_event_shift"]):
            out["event_shifts"].append(key)
        if r["event_flag"] == "True":
            out["event_flags"].append(key)
        if r["first_pose_over_tick"]:
            out["pose_flags"].append(key)
    out["total_events"] = {s: sum(int(r[s + "_events"]) for r in rows) for s in STAGES}
    out["peaks"] = {
        k: peak(rows, k) for k in ("max_position_m", "max_angle_rad", "max_tcp_m")
    }
    out["with_drift"] = {
        k: sum(bool(r[k]) for r in rows) for k in rows[0] if k.startswith("first_")
    }
    return out


def replacement(groups, stage):
    # EXP-003 strict rule: all suites complete, at least one fix and no regressions.
    contrasts = [
        groups["003-shared-" + suite]["controller_contrast"]
        for suite in ("known", "local", "held_out")
    ]
    return any(c["D"][stage]["gain"] for c in contrasts) and not any(
        c[k][stage]["loss"] for c in contrasts for k in FLAGS
    )


def summarize(rows):
    groups = defaultdict(list)
    for r in rows:
        validate(r)
        groups["-".join(r[k] for k in ("task", "mode", "suite"))].append(r)
    require(groups.keys() == COUNTS.keys(), "group inventory")
    reports = {k: summarize_group(k, groups[k]) for k in COUNTS}
    return dict(
        groups=reports,
        exp003_replacement_passes={s: replacement(reports, s) for s in STAGES},
    )


if __name__ == "__main__":
    require(sys.argv[1:] in ([], ["--write"]), "usage: summary.py [--write]")
    with (HERE / "cases.csv").open() as f:
        result = summarize(csv.DictReader(f))
    path = HERE / "summary.json"
    if sys.argv[1:]:
        with path.open("x") as f:
            json.dump(result, f, indent=2, allow_nan=False)
            f.write("\n")
    else:
        require(json.loads(path.read_text()) == result, "summary drift")
    print("Verified all six groups and EXP-003 replacement decisions.")
