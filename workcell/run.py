"""EXP-004 workcell only. Invoke via run.sh, from this directory."""

import contextlib
import csv
import io
import json
import os
import platform
import subprocess
import sys
from importlib.metadata import distributions
from pathlib import Path
from types import SimpleNamespace

import mujoco as mj
import numpy as np

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
OLD = BASE / "gw-robotlab-exp-001/runs/exp001-v1"
FROZEN = OLD / "frozen"
LAB = BASE / "gw-robotlab-exp-003"
sys.path[:0] = [str(HERE.parent), str(FROZEN / "src"), str(LAB)]
import preflight as pf
import pilot
from preflight import digest, require
from pilot import sha
from robot_lab import config, replay, runner, simulation

STARTS = {"001": ("S001", "S020", "S042"), "003": ("S030", "S071", "S072")}
ARMS = {"001": ("nominal", "wide"), "003": ("REPLAY", "BASELINE", "CANDIDATE")}
PINS = json.loads((LAB / "fixtures/pins.json").read_text())
PRIOR = json.loads((LAB / "results.json").read_text())


def read(path):
    return json.loads(path.read_text())


def write(path, obj):
    with path.open("x") as f:
        json.dump(obj, f, indent=2, allow_nan=False)
        f.write("\n")


def inputs(task):
    files = [HERE / k for k in ("run.py", "env.sh", "dependencies.txt")]
    files += [HERE.parent / "preflight.py", OLD / "manifest.json", LAB / "results.json"]
    require(sha(OLD / "manifest.json") == PINS["manifest_sha256"], "manifest")
    for root, hashes in [
        (FROZEN, read(OLD / "manifest.json")["sha256"]),
        (LAB, PRIOR["sha256"]),
        (LAB, PINS["upstream_sha256"]),
    ]:
        for rel, expected in hashes.items():
            require(sha(root / rel) == expected, rel)
            files.append(root / rel)
    for sid in STARTS[task]:
        if task == "001":
            files.append(OLD / "initial" / f"{sid}.npz")
            for arm in ARMS[task]:
                path = OLD / "episodes" / sid / arm
                files.extend(
                    path / f for f in ("trajectory.npz", "events.jsonl", "result.json")
                )
        else:
            path = LAB / "fixtures" / f"{sid}.npz"
            require(sha(path) == PINS["starts"][sid]["fixture_sha256"], sid)
            files.append(path)
    return {str(f.relative_to(BASE)): sha(f) for f in files}


def environment():
    packages = {p.name.lower(): p.version for p in distributions()}
    libs = Path(mj.__file__).parent
    binaries = [
        libs / f"libmujoco.{mj.__version__}.dylib",
        *libs.glob("_*.so"),
        Path(np._core._multiarray_umath.__file__),
        Path(sys.executable).resolve(),
    ]
    return dict(
        packages=packages,
        native=mj.mj_versionString(),
        header=mj.mjVERSION_HEADER,
        python=platform.python_version(),
        os=platform.platform(),
        architecture=platform.machine(),
        cpu=subprocess.check_output(
            ["sysctl", "-n", "machdep.cpu.brand_string"], text=True
        ).strip(),
        logical_cpus=os.cpu_count(),
        threads={
            k: os.environ[k]
            for k in [
                "OPENBLAS_NUM_THREADS",
                "OMP_NUM_THREADS",
                "MKL_NUM_THREADS",
                "VECLIB_MAXIMUM_THREADS",
                "NUMEXPR_NUM_THREADS",
            ]
        },
        build_sha256={p.name: sha(p) for p in binaries},
    )


def archive(task):
    if task == "003":
        result = pilot.run("archive-check.json")
        require(result["starts"] == PRIOR["starts"], "original pilot vs results.json")
        return result["starts"]
    checks = {}
    for sid in STARTS[task]:
        for arm in ARMS[task]:
            with contextlib.redirect_stdout(io.StringIO()) as capture:
                replay.replay(
                    SimpleNamespace(
                        root=OLD, scenario=sid, controller=arm, out=None, viewer=False
                    )
                )
            checks[f"{sid}-{arm}"] = json.loads(capture.getvalue())
    return checks


def model_info(m, xml):
    attributes = """jnt_type jnt_qposadr jnt_dofadr jnt_axis jnt_range dof_damping dof_armature
        actuator_trnid actuator_trntype actuator_gainprm actuator_biasprm actuator_ctrlrange actuator_forcerange
        body_mass body_inertia body_pos body_quat geom_bodyid geom_type geom_size geom_pos geom_quat
        geom_contype geom_conaffinity geom_condim geom_priority geom_friction geom_margin geom_gap
        geom_solref geom_solimp geom_solmix geom_surfacevel site_pos site_size""".split()
    opt = {
        k: np.asarray(getattr(m.opt, k)).tolist()
        for k in dir(m.opt)
        if not k.startswith("_") and not callable(getattr(m.opt, k))
    }
    data = mj.MjData(m)
    require(
        pf.MASK == sum(pf.FLAGS.values()) and data.qpos.dtype == np.float64,
        "state schema or precision",
    )
    return dict(
        schema=pf.describe(m, xml),
        flags=pf.FLAGS,
        precision=str(data.qpos.dtype),
        options=opt,
        integrator=mj.mjtIntegrator(m.opt.integrator).name,
        solver=mj.mjtSolver(m.opt.solver).name,
        cone=mj.mjtCone(m.opt.cone).name,
        geoms=[m.geom(i).name for i in range(m.ngeom)],
        arrays={k: getattr(m, k).tolist() for k in attributes if hasattr(m, k)},
    )


def common_start(m, task, sid, stage, folder):
    # Export directly from only the selected 3.17 archive snapshots (including the pilot fixtures).
    if stage == "source":
        path = (OLD / "initial" if task == "001" else LAB / "fixtures") / f"{sid}.npz"
        with np.load(path) as f:
            require(int(f["mask"]) == pf.MASK, "archive mask")
            original = f["state"]
        data = simulation.restore(m, original)
        require(
            digest(simulation.snapshot(m, data)) == digest(original), "source snapshot"
        )
        fields = {
            k: pf.snapshot(m, data, flag)[None, :] for k, flag in pf.FLAGS.items()
        }
        fields.update(ids=np.array([sid]), poses=pf.pose(m, original)[None, :])
        np.savez_compressed(folder / f"{sid}.npz", **fields)
    else:
        with np.load(folder / f"{sid}.npz") as f:
            fields = dict(f)
    require(fields["ids"].tolist() == [sid], "wrong start")
    check = pf.import_check(m, fields)
    data = mj.MjData(m)
    for k in fields.keys() - {"ids", "poses"}:
        mj.mj_setState(m, data, fields[k][0], pf.FLAGS[k])
    state = simulation.snapshot(m, data)
    if stage == "source":
        require(digest(state) == digest(original), "reconstructed source")
    for k in fields.keys() - {"ids", "poses"}:
        require(digest(pf.snapshot(m, data, pf.FLAGS[k])) == digest(fields[k][0]), k)
    check.update(
        named_sha256=sha(folder / f"{sid}.npz"), native_state_sha256=digest(state)
    )
    return state, check


def run_case(m, c, task, sid, arm, offset, state, stage, path):
    commands = None
    if task == "001":
        base = OLD / "episodes" / sid / arm
        record = read(base / "result.json")
        require(record["offset_mm"] == offset and record["valid"], "offset or result")
        with np.load(base / "trajectory.npz") as f:
            reference = dict(f) if stage == "source" else {"actions": f["actions"]}
        cls = runner.Episode
    else:
        with np.load(LAB / "fixtures" / f"{sid}.npz") as f:
            reference = dict(f) if stage == "source" else {"actions": f["actions"]}
        cls = pilot.Episode
        if arm == "REPLAY":
            commands = reference["actions"]
        elif arm == "CANDIDATE":
            commands = pilot.candidate_commands(c)
            pilot.check_intervention(commands, reference["actions"])
    require(np.isfinite(reference["actions"]).all(), "invalid archive actions")
    ep = cls(
        m,
        c,
        state.copy(),
        arm if task == "001" else "nominal",
        sid,
        offset,
        actions=commands,
    )
    ncon = []
    for aux, _ in ep.stream():
        require(
            not aux.warning.number.any() and np.isfinite(aux.contact.dist).all(),
            "scratch physics",
        )
        ncon.append(aux.ncon)
    a = ep.trace
    pilot.check_trace(a, state)
    if arm == "CANDIDATE":
        pilot.check_intervention(a["actions"], reference["actions"])
    else:
        np.testing.assert_array_equal(a["actions"], reference["actions"])
    if stage == "source":
        if task == "001":
            for k, v in reference.items():
                require(digest(a[k]) == digest(v), f"archive trace: {k}")
            require(
                ep.events
                == [
                    json.loads(x)
                    for x in (base / "events.jsonl").read_text().splitlines()
                ],
                "archive events",
            )
            require(all(record[k] == v for k, v in ep.result.items()), "archive result")
        else:
            old = PRIOR["starts"][sid][arm]
            if arm != "CANDIDATE":
                pilot.verify_nominal(ep, reference, PINS["starts"][sid], c)
            for key in ("states", "actions"):
                require(digest(a[key]) == old[f"{key}_sha256"], key)
            require(
                all(
                    ep.result[k] == old[k]
                    for k in ("M", "D", "classification", "motion_s", "delivery_s")
                ),
                "pilot result",
            )
    # Split the native trace by named fields. Verify packing against field-specific API reads.
    fields = {}
    start = 0
    for k, flag in sorted(pf.FLAGS.items(), key=lambda kv: kv[1]):
        end = start + mj.mj_stateSize(m, flag)
        fields[k] = a["states"][:, start:end]
        start = end
    require(start == len(state), "native layout")
    d = mj.MjData(m)
    for tick, row in enumerate(a["states"]):
        mj.mj_setState(m, d, row, pf.MASK)
        for k, flag in pf.FLAGS.items():
            if fields[k].shape[1]:
                require(digest(pf.snapshot(m, d, flag)) == digest(fields[k][tick]), k)
    time = fields["mjSTATE_TIME"][:, 0]
    err = np.abs(time - time[0] - a["ticks"] * 0.002)
    require(abs(time[0] - 0.5) < 1e-8 and err.max() < 1e-8, "clock")
    np.testing.assert_array_equal(
        fields["mjSTATE_CTRL"][1:], a["actions"].repeat(5, axis=0)
    )
    a["contact_count"] = np.asarray(ncon)
    np.savez_compressed(path, **a)
    return dict(
        result=ep.result,
        events=ep.events,
        trace_sha256=sha(path),
        array_sha256={k: digest(v) for k, v in a.items()},
        start_s=float(time[0]),
        end_s=float(time[-1]),
        max_elapsed_error_s=float(err.max()),
    )


def main(task, stage, out):
    expected = "4.2.0" if stage == "target" else "3.17.0"
    require(
        platform.python_version() == "3.12.11"
        and np.__version__ == "2.6.0"
        and mj.__version__ == mj.mj_versionString() == expected,
        "environment",
    )
    require(
        task in STARTS
        and stage in ("archive", "source", "target")
        and Path(out).name == out
        and out not in (".", ".."),
        "arguments",
    )
    root = HERE / out
    folder = root / f"{task}-{stage}"
    folder.mkdir(parents=True)
    messages = []
    mj.set_mju_user_warning(messages.append)
    report = dict(environment=environment(), inputs=inputs(task), warnings=messages)
    if stage == "archive":
        report["verified"] = archive(task)
    else:
        prior_stage = "archive" if stage == "source" else "source"
        for exp in STARTS:
            prior = read(root / f"{exp}-{prior_stage}/report.json")
            require(prior["inputs"] == inputs(exp), "changed inputs")
        source = root / f"{task}-source"
        xml = FROZEN / "workcell.xml" if task == "001" else LAB / "assets/workcell.xml"
        c, m = (
            config.load(FROZEN / "exp001.toml", xml)
            if task == "001"
            else pilot.load(pilot.DEFAULT)
        )
        require(
            not messages and c == read(OLD / "manifest.json")["config"],
            "compile warning or config change",
        )
        report["model"] = model_info(m, xml)
        if stage == "target":
            src = read(source / "report.json")
            for key in ("xml_sha256", "joints", "actuators", "bodies", "layout"):
                require(
                    src["model"]["schema"][key] == report["model"]["schema"][key], key
                )
            for sid, check in src["migration"].items():
                require(
                    sha(source / f"{sid}.npz") == check["named_sha256"], "named bundle"
                )
        offsets = {
            r["scenario"]: float(r["offset_mm"])
            for r in csv.DictReader((FROZEN / "scenarios.csv").read_text().splitlines())
        }
        report.update(migration={}, settlement={}, cases={})
        for sid in STARTS[task]:
            common, report["migration"][sid] = common_start(m, task, sid, stage, source)
            offset = offsets[sid]
            starts = {}
            if task == "001":
                native = simulation.prepare(m, offset, 250)
                pf.pose(m, native)
                require(np.isfinite(native).all() and not messages, "settlement")
                d = simulation.restore(m, native)
                report["settlement"][sid] = dict(
                    offset_mm=offset,
                    state_sha256=digest(native),
                    time=d.time,
                    qpos=d.qpos.tolist(),
                    qvel=d.qvel.tolist(),
                    warmstart=d.qacc_warmstart.tolist(),
                )
                starts["native"] = native
            else:
                require(
                    offset == PINS["starts"][sid]["nominal"]["offset_mm"],
                    "fixture offset",
                )
            starts["common"] = common
            for mode, state in starts.items():
                for arm in ARMS[task]:
                    key = f"{mode}-{sid}-{arm}"
                    print(task, stage, key, flush=True)
                    row = run_case(
                        m,
                        c,
                        task,
                        sid,
                        arm,
                        offset,
                        state,
                        stage,
                        folder / f"{key}.npz",
                    )
                    require(not messages, "MuJoCo warning")
                    report["cases"][key] = row
    require(not messages, "MuJoCo warning")
    write(folder / "report.json", report)


if __name__ == "__main__":
    main(*sys.argv[1:])
