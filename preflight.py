"""Compare integration-state schemas and tick-zero poses. Never step either engine."""

import argparse
import hashlib
import json
import platform
from pathlib import Path

import mujoco as mj
import numpy as np

ROOT = Path(__file__).resolve().parent
LAB = ROOT.parent / "gw-robotlab-exp-003"
OLD = ROOT.parent / "gw-robotlab-exp-001"
MAZE = ROOT.parent / "gw-robotlab-exp-000/assets/maze.xml"
CELL = LAB / "assets/workcell.xml"
MASK = int(mj.mjtState.mjSTATE_INTEGRATION)
FLAGS = {
    k: int(v)
    for k, v in mj.mjtState.__members__.items()
    if k.startswith("mjSTATE_") and int(v).bit_count() == 1 and int(v) & MASK
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(array):
    return hashlib.sha256(array.tobytes()).hexdigest()


def snapshot(model, data, flag):
    result = np.empty(mj.mj_stateSize(model, flag))
    mj.mj_getState(model, data, result, flag)
    return result


def describe(model, path):
    return {
        "xml_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "joints": [model.joint(i).name for i in range(model.njnt)],
        "actuators": [model.actuator(i).name for i in range(model.nu)],
        "bodies": [model.body(i).name for i in range(model.nbody)],
        "layout": {
            k: digest(getattr(model, k))
            for k in [
                "jnt_type",
                "jnt_qposadr",
                "jnt_dofadr",
                "actuator_trnid",
                "actuator_trntype",
            ]
        },
        "fields": {k: mj.mj_stateSize(model, v) for k, v in FLAGS.items()},
        "mask": MASK,
        "size": mj.mj_stateSize(model, MASK),
    }


def pose(model, state):
    scratch = mj.MjData(model)
    mj.mj_setState(model, scratch, state, MASK)
    np.testing.assert_array_equal(snapshot(model, scratch, MASK), state)
    mj.mj_forward(model, scratch)
    require(not scratch.warning.number.any(), "forward warning")
    a = np.concatenate([scratch.xpos.ravel(), scratch.xmat.ravel()])
    require(np.isfinite(a).all(), "nonfinite pose")
    return a


def starts(model, full):
    if not full:
        for sid in ("S030", "S071", "S072"):
            with np.load(LAB / "fixtures" / f"{sid}.npz") as data:
                require(int(data["mask"]) == MASK, "fixture mask")
                yield sid, data["state"]
        return
    for i in range(1, 101):
        sid = f"S{i:03d}"
        with np.load(OLD / "runs/exp001-v1/initial" / f"{sid}.npz") as data:
            require(int(data["mask"]) == MASK, "archive mask")
            yield "001-" + sid, data["state"]
    roster = json.loads((LAB / "freeze/roster.json").read_text())
    for case in roster["cases"]:
        sid = case["id"]
        location = LAB / "runs/exp003-v1" / sid
        state = np.load(location / "initial.npy")
        require(
            digest(state)
            == json.loads((location / "pair.json").read_text())["state_sha256"],
            "initial digest",
        )
        yield "003-" + sid, state


def export(model, name, full):
    entries = (
        starts(model, full)
        if name == "workcell"
        else [("xml-default", snapshot(model, mj.MjData(model), MASK))]
    )
    fields = {key: [] for key in [*FLAGS, "poses", "ids"]}
    for sid, state in entries:
        data = mj.MjData(model)
        mj.mj_setState(model, data, state, MASK)
        fields["ids"].append(sid)
        for key, flag in FLAGS.items():
            fields[key].append(snapshot(model, data, flag))
        fields["poses"].append(pose(model, state))
        np.testing.assert_array_equal(snapshot(model, data, MASK), state)
    return {k: np.asarray(v) for k, v in fields.items()}


def import_check(model, fields):
    shared = set(fields) - {"ids", "poses"}
    require(shared <= FLAGS.keys(), "source field missing")
    for key in FLAGS.keys() - shared:
        require(
            mj.mj_stateSize(model, FLAGS[key]) == 0, f"unsupported active field: {key}"
        )
    peak = 0.0
    for i, _ in enumerate(fields["ids"]):
        data = mj.MjData(model)
        for key in sorted(shared):
            mj.mj_setState(model, data, fields[key][i], FLAGS[key])
        for key in shared:
            np.testing.assert_array_equal(
                snapshot(model, data, FLAGS[key]), fields[key][i]
            )
        actual = pose(model, snapshot(model, data, MASK))
        peak = max(peak, float(np.max(np.abs(actual - fields["poses"][i]))))
    return {"rows": len(fields["ids"]), "max_abs_pose_component_difference": peak}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["source", "target"])
    parser.add_argument("out", type=Path)
    parser.add_argument(
        "--full",
        action="store_true",
        help="Source only: requires both complete local archives",
    )
    args = parser.parse_args()
    src = args.stage == "source"
    require(
        mj.__version__ == mj.mj_versionString() == ("3.17.0" if src else "4.2.0"),
        "wrong engine",
    )
    require(sum(FLAGS.values()) == MASK, "unmapped flag")
    if src:
        args.out.mkdir(parents=True)
    else:
        original = json.loads((args.out / "source.json").read_text())
    report = {
        "mujoco": mj.__version__,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "system": platform.platform(),
        "flags": FLAGS,
    }
    for name, path in [("workcell", CELL), ("maze", MAZE)]:
        model = mj.MjModel.from_xml_path(str(path))
        info = describe(model, path)
        bundle = args.out / f"{name}.npz"
        if src:
            fields = export(model, name, args.full)
            np.savez_compressed(bundle, **fields)
        else:
            prior = original[name]
            for key in ("xml_sha256", "joints", "actuators", "bodies", "layout"):
                require(info[key] == prior[key], f"model mismatch: {key}")
            require(
                hashlib.sha256(bundle.read_bytes()).hexdigest()
                == prior["bundle_sha256"],
                "changed bundle",
            )
            with np.load(bundle) as data:
                fields = dict(data)
        info["bundle_sha256"] = hashlib.sha256(bundle.read_bytes()).hexdigest()
        info.update(import_check(model, fields))
        report[name] = info
        print(
            name,
            info["mask"],
            info["fields"],
            info["rows"],
            info["max_abs_pose_component_difference"],
        )
    with (args.out / f"{args.stage}.json").open("x") as f:
        json.dump(report, f, indent=2, allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    main()
