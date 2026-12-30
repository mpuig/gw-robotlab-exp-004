"""Check frozen inputs, including the complete EXP-000 archive, before stepping."""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PILOT = HERE.parent / "maze"
SOURCE = HERE.parents[1] / "gw-robotlab-exp-000"
PINS = HERE / "inputs.json"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def array_hash(path):
    # Ignore ZIP metadata and compressor differences on regenerated archives.
    h = hashlib.sha256()
    with np.load(path, allow_pickle=False) as f:
        for key in sorted(f.files):
            a = f[key]
            h.update(json.dumps([key, a.dtype.str, a.shape]).encode())
            h.update(a.tobytes())
    return h.hexdigest()


def inventory(archive):
    source = [
        "scenarios/freeze.json",
        "src/robot_lab/report.py",
        "src/robot_lab/cli.py",
        "evidence/pilot/traces.json",
        "evidence/results.csv",
    ]
    pilot = [
        "pilot.py",
        "compare.py",
        "common.txt",
        "3.17.0.txt",
        "4.2.0.txt",
        "results/pairs.csv",
        "results/3.17.0/verified.json",
        "results/4.2.0/verified.json",
    ]
    return dict(
        source={n: sha(SOURCE / n) for n in source},
        frozen=json.loads((SOURCE / source[0]).read_text()),
        pilot={n: sha(PILOT / n) for n in pilot},
        archive={
            n: sha(archive / n) for n in ["freeze.json", "results.csv", "report.md"]
        },
        episodes={
            p.name: array_hash(p) for p in sorted((archive / "episodes").glob("*.npz"))
        },
    )


def verify(archive):
    expected = json.loads(PINS.read_text())
    if inventory(archive) != expected or len(expected["episodes"]) != 2004:
        raise ValueError("Frozen archive, source or pilot mismatch")
    for name, digest in expected["frozen"].items():
        if sha(SOURCE / name) != digest:
            raise ValueError(name)


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
    print("Frozen inputs and 2004 archive episodes matched.")
