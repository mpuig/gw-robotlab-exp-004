"""Expand the unmodified pilot rollout to every verified EXP-000 row."""

import json
import multiprocessing as mp
import platform
import sys
from pathlib import Path

import numpy as np
import torch
from pilot import (
    REF,
    TARGET,
    ev,
    load,
    mj,
    provenance,
    report,
    require,
    rollout,
    same,
    save,
)
from pins import HERE, PILOT, PINS, SOURCE, sha, verify

MODES = ("native", "fixed")
WORKERS = 4


def configure():
    def fail(message):
        raise RuntimeError(message)

    mj.set_mju_user_warning(fail)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)


def run_case(job):
    archive, out, row, reset, ref_digest = job
    name = report.filename(row)
    tape = load(archive / "episodes" / name)
    version = mj.__version__
    controls = None
    if version == TARGET:
        path = out / REF / "fixed" / name
        require(reset and ref_digest == sha(path), name)
        controls = load(path)["ctrl"]
    episodes, models = {}, {}
    for mode in MODES:
        data, reset, metrics = rollout(row, mode, tape, models, reset, controls)
        if version == REF:
            if mode == "native":
                live = data
                controls = live["ctrl"]
            else:
                require(live.keys() == data.keys(), name)
                for k in live:
                    same(live[k], data[k], (name, k))
        key = f"{mode}/{name}"
        path = out / version / key
        np.savez_compressed(path, **data)
        episodes[key] = dict(**metrics, sha256=sha(path))
    return name, reset, episodes, models[row["board"]]


def read_meta(folder):
    return json.loads((folder / "verified.json").read_text())


def run(archive, out, version):
    require(
        version in (REF, TARGET) and version == mj.__version__ == mj.mj_versionString(),
        version,
    )
    require(ev.ROOT == SOURCE and platform.python_version() == "3.12.8", "runtime")
    configure()
    verify(archive)
    require(
        (out / "audit.log").read_text().rstrip().endswith("Report verified."),
        "original replay",
    )
    rows = report.audit(archive)
    require(
        len(rows) == 2004 and rows == report.read(SOURCE / "evidence/results.csv"),
        "archive",
    )
    runtime = provenance({"inputs.json": sha(PINS)})
    runtime["workers"] = WORKERS
    runtime["scripts"] = {
        s: sha(HERE / s)
        for s in ("run.py", "pins.py", "setup.sh", "env.sh", "audit.sh", "run.sh")
    }
    require(
        runtime["torch_threads"] == [1, 1]
        and runtime["torch_dtype"] == "torch.float32",
        "torch",
    )
    expected = {f"{m}/{report.filename(r)}" for m in MODES for r in rows}
    prior = None
    if version == TARGET:
        prior = read_meta(out / REF)
        baseline = prior["runtime"]
        require(baseline["package"] == baseline["native"] == REF, REF)
        require(
            prior["episodes"].keys() == expected and len(prior["resets"]) == len(rows),
            "coverage",
        )
        for key in runtime.keys() - {
            "package",
            "native",
            "native_id",
            "builds",
            "packages",
        }:
            require(runtime[key] == baseline[key], key)

        def common(packages):
            return {
                k: v for k, v in packages.items() if not k.lower().startswith("mujoco")
            }

        require(
            common(runtime["packages"]) == common(baseline["packages"]), "dependencies"
        )
        for key, record in prior["episodes"].items():
            require(sha(out / REF / key) == record["sha256"], key)
    jobs = []
    for row in rows:
        name = report.filename(row)
        jobs.append(
            (
                archive,
                out,
                row,
                prior["resets"][name] if prior else None,
                prior["episodes"]["fixed/" + name]["sha256"] if prior else None,
            )
        )
    folder = out / version
    for m in MODES:
        (folder / m).mkdir(parents=True)
    models = read_meta(PILOT / "results" / version)["models"]
    resets, episodes = {}, {}
    with mp.get_context("spawn").Pool(WORKERS, initializer=configure) as pool:
        for i, (name, reset, pair, model) in enumerate(pool.imap(run_case, jobs), 1):
            require(model == models[rows[i - 1]["board"]], name)
            resets[name] = reset
            episodes.update(pair)
            if i % 40 == 0 or i == len(rows):
                print(version, i, "/", len(rows), flush=True)
    require(len(resets) == len(rows) and episodes.keys() == expected, "coverage")
    save(
        folder / "verified.json",
        dict(runtime=runtime, models=models, resets=resets, episodes=episodes),
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
