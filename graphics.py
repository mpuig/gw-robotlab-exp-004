"""EXP-004: compare saved poses separately from capture during stepping."""

import argparse
import hashlib
import json
import platform
import sys
import tempfile
from pathlib import Path

import mujoco as mj
import numpy as np
from OpenGL import GL
from PIL import Image

from preflight import MASK, OLD, require

sys.path.insert(0, str(OLD / "src"))
from robot_lab import config, rendering, runner, simulation

ARCHIVE = OLD / "runs/exp001-v1/episodes"
TICKS = range(0, 4001, 100)


def rgb(path):
    with Image.open(path) as frame:
        a = np.asarray(frame)
    require(a.shape == (480, 640, 3) and a.dtype == np.uint8, "invalid image")
    return a


def saved_poses(model, camera, episode, folder):
    # A saved pose is not an integration state. Only 3.17 reads the archive mask.
    poses = folder / "poses.npz"
    if mj.__version__ == "3.17.0":
        require(MASK == 16383, "source mask")
        with np.load(episode / "trajectory.npz") as trace:
            samples = [
                simulation.restore(model, state) for state in trace["states"][::100]
            ]
        np.savez(
            poses,
            **{
                name: np.array([getattr(d, name) for d in samples])
                for name in ("qpos", "qvel", "ctrl", "time")
            },
        )
    data = mj.MjData(model)
    metrics = []
    with np.load(poses) as fields:
        for i, tick in enumerate(TICKS):
            for key in ("qpos", "qvel", "ctrl"):
                getattr(data, key)[:] = fields[key][i]
            data.time = fields["time"][i]
            mj.mj_forward(model, data)
            require(not data.warning.number.any(), "forward warning")
            dest = folder / mj.__version__
            if not i:
                dest.mkdir()
            path = dest / f"{tick:06}.png"
            camera.save(data, path)
            actual = rgb(path)
            expected = rgb(episode / "frames" / path.name).astype(np.int16)
            delta = np.abs(actual - expected)
            if mj.__version__ == "3.17.0":
                require(not delta.any(), f"original pixels differ: {episode} {tick}")
            require(
                delta.mean() < np.abs(actual[::-1] - expected).mean(),
                "possible vertical flip",
            )
            metrics.append(
                {
                    "tick": tick,
                    "changed_pixels": int(np.any(delta, axis=2).sum()),
                    "max_delta": int(delta.max()),
                    "mean_abs": float(delta.mean()),
                    "rgb_sha256": hashlib.sha256(actual.tobytes()).hexdigest(),
                }
            )
    return metrics


def capture_check(model, cfg, camera, episode):
    result = json.loads((episode / "result.json").read_text())
    offset = result["offset_mm"]
    initial = simulation.prepare(model, offset, 250)

    def run(cam, frames):
        stream = runner.Episode(
            model, cfg, initial.copy(), episode.name, episode.parent.name, offset
        )
        for _ in stream.stream(camera=cam, frames=frames):
            pass
        return stream

    plain = run(None, None)
    if mj.__version__ == "3.17.0":
        with np.load(episode / "trajectory.npz") as trace:
            for key in trace.files:
                np.testing.assert_array_equal(plain.trace[key], trace[key])
        require(
            plain.events
            == [
                json.loads(s)
                for s in (episode / "events.jsonl").read_text().splitlines()
            ],
            "reference event mismatch",
        )
    with tempfile.TemporaryDirectory() as tmp:
        frames = Path(tmp) / "frames"
        rendered = run(camera, frames)
        require(len(list(frames.glob("*.png"))) == 41, "frame count")
        for tick in TICKS:
            rgb(frames / f"{tick:06}.png")
    for key in plain.trace:
        np.testing.assert_array_equal(plain.trace[key], rendered.trace[key])
    require(
        plain.events == rendered.events and plain.result == rendered.result,
        "capture changed verdict or events",
    )
    return {
        "trace_equal": True,
        "events_equal": True,
        "result_equal": True,
        "frames": 41,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    root = args.directory
    require(
        mj.__version__ == mj.mj_versionString()
        and mj.__version__ in ("3.17.0", "4.2.0"),
        "wrong engine",
    )
    source = mj.__version__ == "3.17.0"
    if source:
        root.mkdir(parents=True)
    else:
        reference = json.loads((root / "3.17.0.json").read_text())
    require(
        not (root / f"{mj.__version__}.json").exists(), "use a new output directory"
    )
    cfg, model = config.load(config.DEFAULT)
    require(
        cfg["camera"] == "overview" and cfg["capture_every_steps"] == 100,
        "unexpected camera",
    )
    camera = rendering.Camera(model, cfg["camera"])
    try:
        report = {
            "mujoco": mj.__version__,
            "python": platform.python_version(),
            "numpy": np.__version__,
            "system": platform.platform(),
            "backend": rendering.backend(),
            "api": type(camera.renderer).__module__,
            "camera": cfg["camera"],
            "size": [640, 480],
            "source_hash": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "cases": {},
        }
        for key in ("GL_VENDOR", "GL_VERSION", "GL_RENDERER"):
            value = GL.glGetString(getattr(GL, key))
            report[key] = value.decode() if value else None
        for sid in ("S001", "S020", "S042"):
            for script in ("nominal", "wide"):
                name = f"{sid}-{script}"
                episode = ARCHIVE / sid / script
                folder = root / name
                folder.mkdir(exist_ok=not source)
                if not source:
                    require(
                        hashlib.sha256((folder / "poses.npz").read_bytes()).hexdigest()
                        == reference["cases"][name]["poses_sha256"],
                        "changed pose bundle",
                    )
                metrics = saved_poses(model, camera, episode, folder)
                check = capture_check(model, cfg, camera, episode)
                report["cases"][name] = {
                    "poses_sha256": hashlib.sha256(
                        (folder / "poses.npz").read_bytes()
                    ).hexdigest(),
                    "fixed_pose": metrics,
                    "capture": check,
                }
                print(
                    name,
                    sum(m["changed_pixels"] > 0 for m in metrics),
                    "different frames",
                    check,
                )
    finally:
        camera.close()
    with (root / f"{mj.__version__}.json").open("x") as f:
        json.dump(report, f, indent=2, allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    main()
