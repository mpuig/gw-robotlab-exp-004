"""EXP-001: S020 nominal. Always settle in the engine under test."""

import csv
import hashlib
import json
import sys
from pathlib import Path

import mujoco as mj
import numpy as np
from OpenGL import GL

from common import ROOT, SIDE, check, load, pilot, pin

FROZEN = ROOT.parent / "gw-robotlab-exp-001/runs/exp001-v1/frozen"
sys.path.insert(0, str(FROZEN / "src"))
from robot_lab import config, controller, evaluation, rendering, runner, simulation  # noqa: E402

CASE = "native-S020-nominal"
RESULTS = ROOT / "workcell/evidence"


class Workcell:
    stride = 5

    def __init__(self, runtime):
        folder = RESULTS / ("001-" + SIDE)
        report = json.loads(pilot("workcell", folder / "report.json").read_text())
        check(
            report["environment"]["packages"] == runtime["packages"],
            "workcell packages",
        )
        for key, digest in report["inputs"].items():
            if (ROOT.parent / key).is_relative_to(FROZEN):
                pin(ROOT.parent / key, digest)
        self.expected = report["cases"][CASE]
        self.offset = self.expected["result"]["offset_mm"]
        self.native = load(pilot("workcell", folder / (CASE + ".npz")))
        source = pilot("workcell", RESULTS / "001-source" / (CASE + ".npz"))
        self.payload = source.read_bytes()
        self.controls = load(source)["actions"]
        check(self.controls.shape == (800, 5), "command schedule")
        xml = FROZEN / "workcell.xml"
        self.xml = xml.read_text()
        self.cfg, self.model = config.load(FROZEN / "exp001.toml", xml)
        self.prepare_inputs()
        self.frames = self.camera_inputs()
        self.camera = None
        self.runtime = runtime

    def prepare_inputs(self):
        # Replay evaluator inputs, not physics, in the isolated scoring measurement.
        self.observations, self.inputs = [], []
        d, aux = mj.MjData(self.model), mj.MjData(self.model)
        for k, state in enumerate(self.native["states"]):
            mj.mj_setState(self.model, d, state, simulation.MASK)
            simulation.forward(self.model, d, aux)
            check(not aux.warning.number.any(), "forward warning")
            phase = str(self.native["phase"][k])
            if k < 4000 and k % 5 == 0:
                self.observations.append(
                    controller.Observation(
                        k,
                        tuple(d.qpos[simulation.ORDER]),
                        tuple(d.qvel[simulation.ORDER]),
                        phase,
                    )
                )
            block = aux.geom("block")
            goal = aux.site("interior")
            self.inputs.append(
                (
                    k,
                    phase,
                    aux.site("tcp").xpos.copy(),
                    float(d.qpos[3] + d.qpos[4]),
                    d.qvel[:5].copy(),
                    block.xpos.copy(),
                    block.xmat.reshape(3, 3).copy(),
                    goal.xpos.copy(),
                    goal.xmat.reshape(3, 3).copy(),
                )
            )

    def camera_inputs(self):
        # Only the source process decodes the reference integration mask.
        path = Path("poses.npz")
        if SIDE == "source":
            poses = [
                simulation.restore(self.model, state)
                for state in self.native["states"][::100]
            ]
            np.savez(
                path,
                **{
                    key: [getattr(d, key) for d in poses]
                    for key in ("time", "qpos", "qvel", "ctrl")
                },
            )
        fields = load(path)
        frames = []
        for i in range(41):
            d = mj.MjData(self.model)
            d.time = fields["time"][i]
            for key in ("qpos", "qvel", "ctrl"):
                getattr(d, key)[:] = fields[key][i]
            mj.mj_forward(self.model, d)
            check(not d.warning.number.any(), "camera pose")
            frames.append(d)
        hashes = pin(ROOT / "evidence/render/frames.csv")
        self.rgb = [
            r[SIDE + "_rgb_sha256"]
            for r in csv.DictReader(hashes.read_text().splitlines())
            if r["case"] == "S020-nominal"
        ]
        return frames

    def reset(self, measure):
        with measure("reset_s"):
            initial = simulation.prepare(self.model, self.offset, 250)
        np.testing.assert_array_equal(initial, self.native["states"][0])
        return simulation.restore(self.model, initial)

    def check_final(self, d):
        np.testing.assert_array_equal(
            simulation.snapshot(self.model, d), self.native["states"][-1]
        )

    def live(self, measure):
        with measure("live_s"):
            initial = simulation.prepare(self.model, self.offset, 250)
            ep = runner.Episode(
                self.model, self.cfg, initial, "nominal", "S020", self.offset
            )
            result = ep.run()
        check(
            result == self.expected["result"] and ep.events == self.expected["events"],
            "live verdict or events",
        )
        for key in ("states", "actions", "ticks", "action_ticks"):
            np.testing.assert_array_equal(ep.trace[key], self.native[key])
        np.testing.assert_array_equal(ep.trace["actions"], self.controls)
        return dict(
            case="S020-nominal",
            verdict=result["classification"],
            M=result["M"],
            D=result["D"],
            commands=len(ep.trace["actions"]),
            episode_steps=int(ep.trace["ticks"][-1]),
            settlement_steps=250,
        )

    def components(self, measure):
        script = controller.Scripted(self.cfg, "nominal")
        script.reset()
        with measure("inference_s"):
            commands = [script.act(obs).targets_m for obs in self.observations]
        np.testing.assert_array_equal(commands, self.controls)
        judge = evaluation.Evaluator(self.cfg, "nominal", self.model)
        with measure("evaluation_s"):
            for values in self.inputs:
                judge.update(*values)
            result = judge.result()
        check(
            all(self.expected["result"][k] == v for k, v in result.items()),
            "evaluation",
        )
        if self.camera is None:
            self.camera = rendering.Camera(self.model, "overview")
            self.runtime["render"] = dict(
                api=type(self.camera.renderer).__module__,
                backend=rendering.backend(),
                driver=GL.glGetString(GL.GL_VERSION).decode(),
                device=GL.glGetString(GL.GL_RENDERER).decode(),
                camera="overview",
                width=640,
                height=480,
                frames=41,
            )
        renderer = self.camera.renderer
        with measure("render_s"):
            images = []
            for data in self.frames:
                renderer.update_scene(data, camera="overview")
                images.append(renderer.render())
        check(
            all(a.shape == (480, 640, 3) and a.dtype == np.uint8 for a in images),
            "RGB format",
        )
        check(
            [hashlib.sha256(a.tobytes()).hexdigest() for a in images] == self.rgb,
            "pilot RGB mismatch",
        )

    def close(self):
        if self.camera:
            self.camera.close()
