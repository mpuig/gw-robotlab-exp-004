"""EXP-000: fixed board, marked start, seed 1000, frozen waypoint PPO."""

import json
import sys
from pathlib import Path

import numpy as np
import torch

from common import ROOT, VERSION, check, load, pilot, pin, sha

LAB = ROOT.parent / "gw-robotlab-exp-000"
sys.path.insert(0, str(LAB / "src"))
from robot_lab import evaluation as ev  # noqa: E402
from robot_lab.maze_env import GOAL_XY, SUBSTEPS  # noqa: E402

NAME = "fixed-S-1000-ppo_maze.npz"
RESULTS = ROOT / "maze/results"


def score(xpos):
    for command, p in enumerate(xpos[1:], 1):
        if np.linalg.norm(p[:2] - GOAL_XY) < 0.04:
            return "goal", command
        if p[2] < 0.2:
            return "fall", command
        if command == 1500:
            return "timeout", command
    raise RuntimeError("incomplete tape")


class Maze:
    stride = SUBSTEPS

    def __init__(self, runtime):
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        folder = RESULTS / VERSION
        report = json.loads(pilot("maze", folder / "verified.json").read_text())
        expected = report["runtime"]
        freeze = pin(
            LAB / "scenarios/freeze.json", expected["inputs"]["scenarios/freeze.json"]
        )
        ev.verify()
        for key in ("checkpoints/ppo_maze.pth", "assets/maze.xml"):
            pin(LAB / key, json.loads(freeze.read_text())[key])
        for name in ("common.txt", VERSION + ".txt"):
            pilot("maze", ROOT / "maze" / name)
        packages = {
            k.lower(): v
            for k, v in expected["packages"].items()
            if k != "gw-robotlab-exp-000"
        }
        check(
            runtime["packages"] == packages and np.__version__ == "2.5.4",
            "maze packages",
        )
        self.xml = (LAB / "assets/maze.xml").read_text()
        self.env = ev.environment("fixed", "ppo_maze", False)
        self.model = self.env.model
        self.policy = ev.policy("ppo_maze")
        runtime.update(
            torch_threads=[torch.get_num_threads(), torch.get_num_interop_threads()],
            torch_dtype=str(torch.get_default_dtype()),
            device=str(self.policy.device),
            torch_build=sha(Path(torch.__file__).parent / "lib/libtorch_cpu.dylib"),
        )
        check(
            runtime["torch_threads"] == [1, 1]
            and runtime["device"] == "cpu"
            and runtime["torch_dtype"] == "torch.float32",
            "inference",
        )
        self.initial = report["resets"][NAME]["scenario"]
        self.native = load(pilot("maze", folder / "native" / NAME))
        source = pilot("maze", RESULTS / "3.17.0/native" / NAME)
        self.payload = source.read_bytes()
        self.controls = load(source)["ctrl"]
        np.testing.assert_array_equal(self.controls, self.native["ctrl"])
        check(self.controls.shape == (157, 2) and SUBSTEPS == 10, "fixed schedule")

    def reset(self, measure):
        with measure("reset_s"):
            obs, _ = self.env.reset(seed=1000)
        check(ev.scenario_hash(self.env) == self.initial, "reset fingerprint")
        np.testing.assert_array_equal(obs, self.native["obs"][0])
        return self.env.data

    def check_final(self, d):
        check(abs(d.time - 3.14) < 1e-8, "fixed clock")
        np.testing.assert_array_equal(d.qpos, self.native["qpos"][-1])
        np.testing.assert_array_equal(d.qvel, self.native["qvel"][-1])
        np.testing.assert_array_equal(d.xpos[self.env.ball], self.native["xpos"][-1])

    def live(self, measure):
        env = self.env
        with measure("live_s"):
            obs, _ = env.reset(seed=1000)
            actions, poses = [], [env.data.qpos.copy()]
            while True:
                action = self.policy.predict(obs, deterministic=True)[0]
                obs, _, term, trunc, info = env.step(action)
                actions.append(action)
                poses.append(env.data.qpos.copy())
                if term or trunc:
                    break
            outcome = "goal" if info["success"] else "fall" if term else "timeout"
        check(
            not env.data.warning.number.any()
            and outcome == "goal"
            and env.steps == 157,
            "maze verdict",
        )
        self.check_final(env.data)
        np.testing.assert_array_equal(actions, self.native["actions"])
        np.testing.assert_array_equal(poses, self.native["qpos"])
        return dict(
            case="fixed-S-1000-ppo_maze",
            verdict=outcome,
            commands=env.steps,
            episode_steps=env.steps * SUBSTEPS,
            settlement_steps=0,
        )

    def components(self, measure):
        with measure("inference_s"):
            actions = [
                self.policy.predict(o, deterministic=True)[0]
                for o in self.native["obs"][:-1]
            ]
        np.testing.assert_array_equal(actions, self.native["actions"])
        with measure("evaluation_s"):
            verdict = score(self.native["xpos"])
        check(verdict == ("goal", 157), "sampled score")

    def close(self):
        self.env.close()
