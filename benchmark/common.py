"""Pilot inputs and runtime checks."""

import hashlib
import os
import platform
import sys
from importlib.metadata import distributions
from pathlib import Path

import mujoco as mj
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
VERSIONS = {"source": "3.17.0", "target": "4.2.0"}
VERSION = mj.__version__
SIDE = {v: k for k, v in VERSIONS.items()}[VERSION]
INPUTS = {}


def check(ok, label):
    if not ok:
        raise RuntimeError(label)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pin(path, expected=None):
    key = str(path.relative_to(ROOT.parent))
    INPUTS[key] = sha(path)
    if expected:
        check(INPUTS[key] == expected, key)
    return path


def pilot(task, path):
    folder = ROOT / task
    hashes = {}
    for line in (folder / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split(maxsplit=1)
        hashes[folder / name] = digest
    return pin(path, hashes[path])


def load(path):
    with np.load(path, allow_pickle=False) as f:
        return dict(f)


def environment(task, side):
    check(mj.__version__ == mj.mj_versionString() == VERSIONS[side], "engine")
    check(
        platform.python_version() == ("3.12.8" if task == "maze" else "3.12.11"),
        "Python",
    )
    libs = Path(mj.__file__).parent
    builds = [
        Path(sys.executable).resolve(),
        Path(np._core._multiarray_umath.__file__),
        libs / f"libmujoco.{VERSION}.dylib",
        *libs.glob("_*.so"),
    ]
    return dict(
        native=mj.mj_versionString(),
        python=platform.python_version(),
        builds={p.name: sha(p) for p in sorted(builds)},
        packages={d.name.lower(): d.version for d in distributions()},
        threads={
            k: v
            for k, v in os.environ.items()
            if k
            in (
                "OMP_NUM_THREADS",
                "OPENBLAS_NUM_THREADS",
                "MKL_NUM_THREADS",
                "VECLIB_MAXIMUM_THREADS",
                "NUMEXPR_NUM_THREADS",
            )
        },
        inputs=INPUTS,
    )
