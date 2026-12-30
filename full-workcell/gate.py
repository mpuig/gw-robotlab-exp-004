"""Freeze the physics inputs and verify both original archives, without rendering."""

import csv
import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent / "runs/full-workcell"
PILOT = HERE.parent / "workcell"
sys.path[:0] = [str(HERE), str(PILOT)]
import run as pilot_run
from run import BASE, OLD, LAB, FROZEN, require, read, write, sha, mj, np
import evaluate

THREE = LAB / "runs/exp003-v1"
BUNDLE = HERE.parent / "evidence/full/workcell.npz"
LOCK = HERE / "inputs.json"


def now():
    return datetime.now(UTC).isoformat()


def roster(task):
    if task == "001":
        rows = list(csv.DictReader((FROZEN / "scenarios.csv").read_text().splitlines()))
        require(
            [r["scenario"] for r in rows] == [f"S{i:03}" for i in range(1, 101)],
            "001 roster",
        )
        return [
            dict(
                id=r["scenario"],
                offset_mm=float(r["offset_mm"]),
                suite="official",
                order=["nominal", "wide"],
            )
            for r in rows
        ]
    return [
        dict(c, order=list(evaluate.order(i)))
        for i, c in enumerate(read(LAB / "freeze/roster.json")["cases"])
    ]


def archive_path(task, sid, arm):
    if task == "001":
        return OLD / "episodes" / sid / arm / "trajectory.npz"
    return THREE / sid / f"{arm}.npz"


def tree(files):
    hashes = {str(p.relative_to(BASE)): sha(p) for p in files}
    data = json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode()
    return dict(files=len(hashes), sha256=hashlib.sha256(data).hexdigest())


def inputs():
    files = [HERE / k for k in ("gate.py", "PLAN.md", "env.sh")]
    files += [
        PILOT / "compare.py",
        BUNDLE,
        BUNDLE.parent / "source.json",
        LAB / "evidence/v1/audit.json",
        THREE / "run.json",
        THREE / "complete.json",
    ]
    files += list((LAB / "freeze").glob("*"))
    require(
        sha(BUNDLE) == read(BUNDLE.parent / "source.json")["workcell"]["bundle_sha256"],
        "named inputs",
    )
    for task in ("001", "003"):
        files.extend(BASE / k for k in pilot_run.inputs(task))
    files.extend(LAB / k for k in read(LAB / "freeze/inputs.json")["inputs"]["files"])
    archives = {}
    for task in ("001", "003"):
        paths = []
        for c in roster(task):
            sid = c["id"]
            paths += (
                [OLD / "initial" / f"{sid}.npz"]
                if task == "001"
                else [THREE / sid / "pair.json", THREE / sid / "initial.npy"]
            )
            for arm in c["order"]:
                p = archive_path(task, sid, arm)
                paths.append(p)
                if task == "001":
                    paths.extend([p.parent / "result.json", p.parent / "events.jsonl"])
        archives[task] = tree(paths)
    return dict(
        files={str(p.relative_to(BASE)): sha(p) for p in sorted(set(files))},
        archives=archives,
    )


def locked():
    require(read(LOCK)["inputs"] == inputs(), "input drift")
    return sha(LOCK)


def replay_one(case):
    pilot_run.STARTS["001"] = [case["id"]]
    return pilot_run.archive("001")


def archive(task):
    lock = locked()
    require(mj.__version__ == mj.mj_versionString() == "3.17.0", "archive version")
    start = now()
    if task == "001":
        with ProcessPoolExecutor(max_workers=3) as pool:
            results = {
                k: v
                for item in pool.map(replay_one, roster(task))
                for k, v in item.items()
            }
        require(
            len(results) == 200
            and all(r["first_divergent_tick"] is None for r in results.values()),
            "replay",
        )
    else:
        results = evaluate.check(THREE)
        require(results == read(LAB / "evidence/v1/audit.json"), "003 original audit")
    write(
        ROOT / f"{task}-archive.json",
        dict(inputs=lock, start=start, end=now(), verified=results),
    )
    print(task, "archive passed", flush=True)


if __name__ == "__main__":
    match sys.argv[1:]:
        case ["freeze"]:
            evaluate.verify()
            write(LOCK, dict(inputs=inputs(), utc=now()))
        case ["archive", task] if task in ("001", "003"):
            archive(task)
        case ["verify"]:
            print(locked())
        case _:
            sys.exit("freeze | verify | archive 001|003")
