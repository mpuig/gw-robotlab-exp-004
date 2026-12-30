"""Post hoc: cross the two S030 pose sequences with both collision detectors, no stepping."""

import collections
import hashlib
import json
import sys
from pathlib import Path

import mujoco as mj
import numpy as np

from preflight import CELL, MASK, ROOT, require

CASE = "common-S030-BASELINE"
ENGINES = {"3.17.0": "source", "4.2.0": "target"}
TICKS = np.arange(805, 812)


def extract(model, root, side):
    folder = ROOT / "workcell/evidence" / f"003-{side}"
    record = json.loads((folder / "report.json").read_text())["cases"][CASE]
    path = folder / f"{CASE}.npz"
    require(
        hashlib.sha256(path.read_bytes()).hexdigest() == record["trace_sha256"],
        "changed trace",
    )
    data = mj.MjData(model)
    poses = []
    with np.load(path) as archive:
        for tick in TICKS:
            mj.mj_setState(model, data, archive["states"][tick], MASK)
            poses.append(data.qpos.copy())
        with (root / f"{side}.npz").open("xb") as out:
            np.savez(
                out,
                poses=poses,
                counts=archive["contact_count"][TICKS],
                joints=[model.joint(i).name for i in range(model.njnt)],
                qposadr=model.jnt_qposadr,
                types=model.jnt_type,
            )


def inspect(model, root, side):
    out = {}
    for label in ENGINES.values():
        rows = []
        with np.load(root / f"{label}.npz") as a:
            np.testing.assert_array_equal(
                a["joints"], [model.joint(i).name for i in range(model.njnt)]
            )
            np.testing.assert_array_equal(a["qposadr"], model.jnt_qposadr)
            np.testing.assert_array_equal(a["types"], model.jnt_type)
            for tick, pose, count in zip(TICKS, a["poses"], a["counts"], strict=True):
                d = mj.MjData(model)
                d.qpos[:] = pose
                mj.mj_fwdPosition(model, d)
                require(not d.warning.number.any(), "warning")
                if label == side:
                    require(d.ncon == count, "cannot reproduce native count")
                pairs = collections.defaultdict(list)
                for c in d.contact:
                    name = "/".join(sorted(model.geom(int(i)).name for i in c.geom))
                    pairs[name].append(float(c.dist))
                rows.append(
                    {
                        "tick": int(tick),
                        "pose_sha256": hashlib.sha256(pose.tobytes()).hexdigest(),
                        "distances_m": pairs,
                    }
                )
                if tick == 808:
                    print(mj.__version__, label, {k: len(v) for k, v in pairs.items()})
        out[label] = rows
    with (root / f"{mj.__version__}.json").open("x") as f:
        json.dump(out, f, indent=2, allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    stage, dest = sys.argv[1:]
    require(stage in ("extract", "inspect"), "stage")
    folder = Path(dest)
    folder.mkdir(exist_ok=True, parents=True)
    fn = extract if stage == "extract" else inspect
    fn(mj.MjModel.from_xml_path(str(CELL)), folder, ENGINES[mj.__version__])
