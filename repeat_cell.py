"""Reproduce the workcell from the public EXP-003 checkout and named states only."""

import argparse
import csv
import hashlib
import json
import platform
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import mujoco as mj
import numpy as np

from preflight import FLAGS, LAB, ROOT, digest, require, snapshot

sys.path.insert(0, str(LAB))
import pilot
from src.robot_lab import simulation

VERSIONS = {"3.17.0": "source", "4.2.0": "target"}
HASHES = ROOT / "evidence/workcell-hashes.csv"
BUNDLE = ROOT / "evidence/full/workcell.npz"


def read(path):
    return json.loads(path.read_text())


def fingerprint(record):
    content = {k: record[k] for k in ("result", "events", "array_sha256")}
    return hashlib.sha256(
        json.dumps(
            content, sort_keys=True, allow_nan=False, separators=(",", ":")
        ).encode()
    ).hexdigest()


def export(folder):
    # Maintainer operation. Not needed when verifying a fresh checkout.
    rows = []
    for version, stage in VERSIONS.items():
        for task, total in [("001", 400), ("003", 869)]:
            cases = read(folder / f"{task}-{stage}/report.json")["cases"]
            require(len(cases) == total, task)
            for key, record in sorted(cases.items()):
                rows.append(
                    [
                        version,
                        task,
                        key,
                        record["result"]["classification"],
                        fingerprint(record),
                    ]
                )
    with HASHES.open("x", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(["version", "task", "case", "classification", "sha256"])
        out.writerows(rows)


def cases():
    require(
        pilot.sha(BUNDLE)
        == read(BUNDLE.parent / "source.json")["workcell"]["bundle_sha256"],
        "bundle",
    )
    require(
        pilot.sha(LAB / "freeze/inputs.json")
        == "fd8cf343b6e682059fd0f40515f8a41dda72b7c38ac71338c74b1d2d1bbc384a",
        "input lock",
    )
    for name, sha in read(LAB / "freeze/inputs.json")["inputs"]["files"].items():
        require(pilot.sha(LAB / name) == sha, name)
    require(
        pilot.sha(LAB / "freeze/roster.json")
        == "f0cb32f31cd959c3b3998f7703059b94565953b6b0551e0a316de72e9ff9fd1f",
        "roster",
    )
    with (LAB / "fixtures/exp001-v1.csv").open() as f:
        offsets = {
            "001-" + r["scenario"]: float(r["offset_mm"]) for r in csv.DictReader(f)
        }
    offsets.update(
        {
            "003-" + r["id"]: r["offset_mm"]
            for r in read(LAB / "freeze/roster.json")["cases"]
        }
    )
    with np.load(BUNDLE, allow_pickle=False) as source:
        fields = dict(source)
    require(fields.pop("ids").tolist() == list(offsets), "case order")
    fields.pop("poses")
    require(set(fields) == set(read(BUNDLE.parent / "source.json")["flags"]), "fields")
    for i, (key, offset) in enumerate(offsets.items()):
        yield key, offset, {k: v[i] for k, v in fields.items()}


def play(case):
    key, offset, fields = case
    task, sid = key.split("-")
    c, m = pilot.load(pilot.DEFAULT)
    d = mj.MjData(m)
    for field in FLAGS.keys() - fields.keys():
        require(mj.mj_stateSize(m, FLAGS[field]) == 0, field)
    for field, value in fields.items():
        mj.mj_setState(m, d, value, FLAGS[field])
    for field, value in fields.items():
        np.testing.assert_array_equal(snapshot(m, d, FLAGS[field]), value)
    starts = {"shared": simulation.snapshot(m, d)}
    if task == "001":
        starts["native"] = simulation.prepare(m, offset, 250)
        arms = {"nominal": None, "wide": None}
    else:
        arms = {"BASELINE": None, "CANDIDATE": pilot.candidate_commands(c)}
        if sid in pilot.STARTS:
            with np.load(LAB / f"fixtures/{sid}.npz") as fixture:
                arms["REPLAY"] = fixture["actions"]
    output = {}
    for mode, initial in starts.items():
        for arm, commands in arms.items():
            ep = pilot.Episode(
                m,
                c,
                initial.copy(),
                arm if task == "001" else "nominal",
                sid,
                offset,
                actions=commands,
            )
            contacts = []
            for data, _ in ep.stream():
                require(not data.warning.number.any(), "warning")
                contacts.append(data.ncon)
            pilot.check_trace(ep.trace, initial)
            ep.trace["contact_count"] = np.array(contacts)
            record = {
                "result": ep.result,
                "events": ep.events,
                "array_sha256": {k: digest(v) for k, v in ep.trace.items()},
            }
            output[task, f"{mode}-{sid}-{arm}"] = fingerprint(record)
    return output


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--workers", type=int, choices=range(1, 5), default=2)
    p.add_argument(
        "--export",
        type=Path,
        help="maintainer: create the digest ledger from checked raw reports",
    )
    args = p.parse_args()
    if args.export:
        export(args.export)
        return
    require(
        mj.__version__ == mj.mj_versionString()
        and mj.__version__ in VERSIONS
        and np.__version__ == "2.6.0"
        and platform.python_version() == "3.12.11",
        "environment",
    )
    with HASHES.open() as f:
        rows = [r for r in csv.DictReader(f) if r["version"] == mj.__version__]
    expected = {(r["task"], r["case"]): r["sha256"] for r in rows}
    require(len(expected) == len(rows) == 1269, "ledger")
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for result in pool.map(play, cases(), chunksize=4):
            for key, value in result.items():
                require(expected.pop(key) == value, f"trace or result mismatch: {key}")
    require(not expected, "missing episodes")
    print(
        mj.__version__,
        len(rows),
        "workcell runs matched, including actions, states and events",
    )


if __name__ == "__main__":
    main()
