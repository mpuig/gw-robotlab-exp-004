"""Extend the unchanged pilot camera checks to the complete EXP-001 roster."""

import argparse
import csv
import hashlib
import json
import multiprocessing as mp
import platform
from pathlib import Path

import graphics as g
from preflight import OLD, require

ROSTER = OLD / "scenarios/exp001-v1.csv"
VERSIONS = ("3.17.0", "4.2.0")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def batch(task):
    root, rows = task
    version = g.mj.__version__
    source = version == VERSIONS[0]
    cfg, model = g.config.load(g.config.DEFAULT)
    camera = g.rendering.Camera(model, cfg["camera"])
    results = {}
    try:
        context = {
            key: g.GL.glGetString(getattr(g.GL, key)).decode()
            for key in ("GL_VENDOR", "GL_RENDERER", "GL_VERSION")
        }
        context.update(
            backend=g.rendering.backend(),
            camera=cfg["camera"],
            api=type(camera.renderer).__module__,
            python=platform.python_version(),
            numpy=g.np.__version__,
            pillow=g.Image.__version__,
        )
        for row in rows:
            sid = row["scenario"]
            for arm in ("nominal", "wide"):
                key = f"{sid}-{arm}"
                folder = root / key
                episode = g.ARCHIVE / sid / arm
                require(
                    json.loads((episode / "result.json").read_text())["offset_mm"]
                    == float(row["offset_mm"]),
                    key,
                )
                if source:
                    folder.mkdir()
                else:
                    require(
                        sha(folder / "poses.npz")
                        == (folder / "source.sha256").read_text(),
                        key,
                    )
                capture = g.capture_check(model, cfg, camera, episode)
                frames = g.saved_poses(model, camera, episode, folder)
                pose_hash = sha(folder / "poses.npz")
                if source:
                    (folder / "source.sha256").write_text(pose_hash)
                results[key] = {
                    "capture": capture,
                    "fixed_pose": frames,
                    "poses_sha256": pose_hash,
                }
            print(version, sid, flush=True)
    finally:
        camera.close()
    return context, results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--workers", type=int, default=2, choices=(1, 2, 3, 4))
    args = parser.parse_args()
    version = g.mj.__version__
    require(version in VERSIONS and version == g.mj.mj_versionString(), "version")
    with ROSTER.open() as f:
        rows = list(csv.DictReader(f))
    require(
        [r["scenario"] for r in rows] == [f"S{i:03}" for i in range(1, 101)], "roster"
    )
    root = args.directory
    inputs = {
        p.name: sha(p)
        for p in [
            ROSTER,
            Path(__file__),
            Path(g.__file__),
            g.config.DEFAULT,
            OLD / "assets/workcell.xml",
        ]
    }
    if version == VERSIONS[0]:
        root.mkdir(parents=True)
    else:
        old = json.loads((root / "3.17.0.json").read_text())
        require(
            old["inputs"] == inputs and len(old["cases"]) == 200, "source incomplete"
        )
    with mp.get_context("spawn").Pool(args.workers) as pool:
        parts = pool.map(
            batch, [(root, rows[i :: args.workers]) for i in range(args.workers)]
        )
    context = parts[0][0]
    require(all(p[0] == context for p in parts), "mixed graphics environments")
    cases = {k: v for _, group in parts for k, v in group.items()}
    require(len(cases) == 200, "incomplete")
    if version == VERSIONS[1]:
        require(old["context"] == context, "unmatched environments")
        for k, c in cases.items():
            require(c["poses_sha256"] == old["cases"][k]["poses_sha256"], k)
    with (root / f"{version}.json").open("x") as out:
        json.dump(
            {"version": version, "context": context, "inputs": inputs, "cases": cases},
            out,
            allow_nan=False,
            sort_keys=True,
        )
        out.write("\n")


if __name__ == "__main__":
    main()
