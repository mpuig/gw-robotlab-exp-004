"""Capture one gated task/engine. Inputs and output locations are intentionally fixed."""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gate as g
from gate import OLD, FROZEN, LAB, ROOT, THREE, require, read, write, sha, mj, np
from run import pf, config, runner, simulation, pilot, environment, model_info

SEAL = g.HERE / "capture.json"
TASKS = ("001", "003")


def keys(task):
    return [
        f"{mode}-{c['id']}-{arm}"
        for c in g.roster(task)
        for mode in modes(task)
        for arm in c["order"]
    ]


def modes(task):
    return ("native", "shared") if task == "001" else ("shared",)


def seal():
    inputs = g.locked()
    checks = {}
    for task in TASKS:
        path = ROOT / f"{task}-archive.json"
        record = read(path)
        require(record["inputs"] == inputs, "archive inputs")
        if task == "001":
            require(
                len(record["verified"]) == 200
                and all(
                    row["first_divergent_tick"] is None
                    for row in record["verified"].values()
                ),
                "001 replay",
            )
        else:
            require(
                record["verified"] == read(LAB / "evidence/v1/audit.json"), "003 audit"
            )
        checks[task] = sha(path)
    return dict(inputs=inputs, archives=checks, runner=sha(Path(__file__)))


def check_reports(stage):
    for task in TASKS:
        path = ROOT / f"{task}-{stage}"
        report = read(path / "report.json")
        require(
            report["seal"] == sha(SEAL) and list(report["cases"]) == keys(task),
            "capture coverage",
        )
        for key, row in report["cases"].items():
            require(sha(path / f"{key}.npz") == row["trace_sha256"], "capture file")


def load(task):
    if task == "001":
        return config.load(FROZEN / "exp001.toml", FROZEN / "workcell.xml")
    return pilot.load(pilot.DEFAULT)


def starts(task, stage, model):
    with np.load(g.BUNDLE) as f:
        named = dict(f)
    ids = named.pop("ids").tolist()
    poses = named.pop("poses")
    require(
        ids == [f"{t}-{c['id']}" for t in TASKS for c in g.roster(t)], "bundle order"
    )
    require(
        set(named) == set(read(g.BUNDLE.parent / "source.json")["flags"])
        and named.keys() <= pf.FLAGS.keys(),
        "field names",
    )
    for key in pf.FLAGS.keys() - named.keys():
        require(mj.mj_stateSize(model, pf.FLAGS[key]) == 0, "active new field")
    states = {}
    for case in g.roster(task):
        sid = case["id"]
        i = ids.index(f"{task}-{sid}")
        data = mj.MjData(model)
        for key, values in named.items():
            mj.mj_setState(model, data, values[i], pf.FLAGS[key])
        for key, values in named.items():
            require(
                pf.digest(pf.snapshot(model, data, pf.FLAGS[key]))
                == pf.digest(values[i]),
                "named readback",
            )
        state = simulation.snapshot(model, data)
        np.testing.assert_array_equal(pf.pose(model, state), poses[i])
        if stage == "source":
            if task == "001":
                with np.load(OLD / "initial" / f"{sid}.npz") as f:
                    require(int(f["mask"]) == pf.MASK, "archive mask")
                    original = f["state"]
            else:
                original = np.load(THREE / sid / "initial.npy")
            require(pf.digest(state) == pf.digest(original), "archive start")
        states[sid] = state
    return states


def reference(task, sid, arm, ep):
    path = g.archive_path(task, sid, arm)
    if task == "001":
        row = read(path.parent / "result.json")
        events = [
            json.loads(s)
            for s in (path.parent / "events.jsonl").read_text().splitlines()
        ]
    else:
        row = read(THREE / sid / "pair.json")[arm]
        events = row["events"]
    require(
        ep.events == events and all(row[k] == v for k, v in ep.result.items()),
        "archive result/events",
    )
    with np.load(path) as f:
        require(set(f) == ep.trace.keys(), "archive keys")
        for key, a in ep.trace.items():
            b = f[key]
            require(
                a.dtype == b.dtype
                and a.shape == b.shape
                and pf.digest(a) == pf.digest(b),
                f"archive {key}",
            )


def episode(task, stage, path, c, m, case, arm, state):
    sid = case["id"]
    commands = None
    if arm == "REPLAY":
        commands = g.evaluate.reference(sid)["actions"]
    elif arm == "CANDIDATE":
        commands = pilot.candidate_commands(c)
        pilot.check_intervention(commands, g.evaluate.baseline_commands(c))
    cls = runner.Episode if task == "001" else pilot.Episode
    ep = cls(
        m,
        c,
        state.copy(),
        arm if task == "001" else "nominal",
        sid,
        case["offset_mm"],
        actions=commands,
    )
    contacts = []
    for aux, _ in ep.stream():
        require(
            not aux.warning.number.any() and np.isfinite(aux.contact.dist).all(),
            "scratch physics",
        )
        contacts.append(aux.ncon)
    a = ep.trace
    pilot.check_trace(a, state)
    with np.load(g.archive_path(task, sid, arm)) as archive:
        require(
            pf.digest(a["actions"]) == pf.digest(archive["actions"]), "command bytes"
        )
    if stage == "source":
        reference(task, sid, arm, ep)
    # Check native packing using the field API at both endpoints; audit all controls and clocks.
    d = mj.MjData(m)
    fields = {}
    end = 0
    for key, flag in sorted(pf.FLAGS.items(), key=lambda x: x[1]):
        start, end = end, end + mj.mj_stateSize(m, flag)
        fields[key] = a["states"][:, start:end]
        for i in (0, -1):
            mj.mj_setState(m, d, a["states"][i], pf.MASK)
            np.testing.assert_array_equal(pf.snapshot(m, d, flag), fields[key][i])
    require(end == len(state), "packing")
    np.testing.assert_array_equal(
        fields["mjSTATE_CTRL"][1:], a["actions"].repeat(5, axis=0)
    )
    time = fields["mjSTATE_TIME"][:, 0]
    err = float(abs(time - time[0] - a["ticks"] * 0.002).max())
    require(abs(time[0] - 0.5) < 1e-8 and err < 1e-8, "clock")
    a["contact_count"] = np.array(contacts)
    np.savez_compressed(path, **a)
    return dict(
        result=ep.result,
        events=ep.events,
        trace_sha256=sha(path),
        array_sha256={k: pf.digest(v) for k, v in a.items()},
        max_elapsed_error_s=err,
    )


def measure(task, stage, case, shared):
    messages = []
    mj.set_mju_user_warning(messages.append)
    c, m = load(task)
    sid = case["id"]
    rows = {}
    for mode in modes(task):
        state = (
            simulation.prepare(m, case["offset_mm"], 250)
            if mode == "native"
            else shared
        )
        pf.pose(m, state)
        require(np.isfinite(state).all() and not messages, "initialization")
        for arm in case["order"]:
            key = f"{mode}-{sid}-{arm}"
            path = ROOT / f"{task}-{stage}" / f"{key}.npz"
            rows[key] = episode(task, stage, path, c, m, case, arm, state)
            require(not messages, "engine warning")
    return rows


def capture(task, stage):
    require(read(SEAL)["binding"] == seal(), "changed capture inputs")
    if stage == "target":
        check_reports("source")
    env = environment()
    version = "3.17.0" if stage == "source" else "4.2.0"
    require(
        env["python"] == "3.12.11"
        and mj.__version__ == env["native"] == version
        and np.__version__ == "2.6.0"
        and set(env["threads"].values()) == {"1"},
        "environment",
    )
    folder = ROOT / f"{task}-{stage}"
    folder.mkdir()
    messages = []
    mj.set_mju_user_warning(messages.append)
    c, m = load(task)
    require(c == read(OLD / "manifest.json")["config"], "config")
    model = model_info(
        m, FROZEN / "workcell.xml" if task == "001" else LAB / "assets/workcell.xml"
    )
    prior = read(g.PILOT / "evidence" / folder.name / "report.json")
    require(
        model == prior["model"] and env == prior["environment"],
        "pilot model or environment",
    )
    states = starts(task, stage, m)
    require(not messages, "preflight warning")
    report = dict(
        seal=sha(SEAL),
        start=g.now(),
        environment=env,
        model=model,
        shared={sid: pf.digest(a) for sid, a in states.items()},
        cases={},
    )
    with ProcessPoolExecutor(max_workers=3) as pool:
        jobs = [
            pool.submit(measure, task, stage, c, states[c["id"]])
            for c in g.roster(task)
        ]
        for i, job in enumerate(jobs, 1):
            report["cases"].update(job.result())
            if i % 20 == 0:
                print(folder.name, i, flush=True)
    require(list(report["cases"]) == keys(task), "coverage")
    report["end"] = g.now()
    write(folder / "report.json", report)
    print(folder.name, "passed", flush=True)


if __name__ == "__main__":
    match sys.argv[1:]:
        case ["seal"]:
            write(SEAL, dict(binding=seal(), utc=g.now()))
        case [task, stage] if task in TASKS and stage in ("source", "target"):
            capture(task, stage)
        case _:
            sys.exit("seal | 001|003 source|target")
