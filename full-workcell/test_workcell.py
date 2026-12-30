"""Public evidence checks; no original archives or MuJoCo required."""

import csv
import hashlib
import json
import sys
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "workcell")]
import compare
import summary


def read(name):
    return json.loads((HERE / name).read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (HERE / "cases.csv").open() as f:
            cls.rows = list(csv.DictReader(f))

    def test_bindings(self):
        lock = read("inputs.json")
        binding = read("capture.json")["binding"]
        info = read("verification.json")
        self.assertEqual(info["seal"], sha(HERE / "capture.json"))
        self.assertEqual(binding["inputs"], sha(HERE / "inputs.json"))
        self.assertEqual(binding["runner"], sha(HERE / "rollout.py"))
        for rel, h in lock["inputs"]["files"].items():
            if rel.startswith("gw-robotlab-exp-004/"):
                self.assertEqual(sha(HERE.parent / rel.split("/", 1)[1]), h)
        for key, v in info["captures"].items():
            self.assertEqual(
                sha(HERE.parent / "workcell/evidence" / key / "report.json"),
                v["pilot_report_sha256"],
            )
        self.assertLess(lock["utc"], min(v["start"] for v in info["archives"].values()))
        self.assertLess(
            max(v["end"] for k, v in info["captures"].items() if k.endswith("source")),
            min(
                v["start"] for k, v in info["captures"].items() if k.endswith("target")
            ),
        )

    def test_coverage_and_rule(self):
        self.assertEqual(len(self.rows), 1269)
        result = summary.summarize(self.rows)
        self.assertEqual(result, read("summary.json"))
        gates = read("verification.json")["exp003_replacement"]
        self.assertEqual(
            result["exp003_replacement_passes"],
            {k: v["passes"] for k, v in gates.items()},
        )
        with self.assertRaises(ValueError):
            summary.summarize(self.rows[:-1])
        with self.assertRaises(ValueError):
            summary.summarize(self.rows + [self.rows[0]])

    def test_miss_has_no_delta(self):
        missed = next(r for r in self.rows if r["source_D"] == "False")
        with self.assertRaisesRegex(ValueError, "shared delta"):
            summary.validate(dict(missed, D_delta_ticks="0"))

    def test_changed_direction(self):
        self.assertEqual(summary.transition("False", "True"), "gain")
        self.assertEqual(summary.transition("True", "False"), "loss")

    def test_pose_and_event_boundaries(self):
        a = dict(
            block_pos=np.zeros((3, 3)),
            tcp=np.zeros((3, 3)),
            block_quat=np.tile([1.0, 0, 0, 0], (3, 1)),
            opening=np.zeros(3),
        )
        for k in ("actions", "ticks", "action_ticks", "mjSTATE_CTRL", "phase"):
            a[k] = np.zeros(3)
        b = {k: v.copy() for k, v in a.items()}
        b["block_pos"][:, 0] = [0, 1e-5, 1.01e-5]
        b["block_quat"] *= -1
        d = compare.difference(a, b)
        self.assertEqual(d["first_position_over_tick"], 2)
        self.assertIsNone(d["first_angle_over_tick"])
        event = [dict(type="enter", tick=5)]
        self.assertFalse(compare.events(event, [dict(type="enter", tick=6)])["flagged"])
        self.assertTrue(compare.events(event, [dict(type="enter", tick=7)])["flagged"])
        self.assertTrue(compare.events(event, [])["flagged"])
        self.assertTrue(compare.events(event, [dict(type="exit", tick=5)])["flagged"])

    def test_dwell_includes_deadline(self):
        inside = np.ones(4001, dtype=bool)
        inside[:3500] = False
        self.assertEqual(compare.qualified(inside, 500), 4000)
        inside[3500] = False
        self.assertIsNone(compare.qualified(inside, 500))


if __name__ == "__main__":
    unittest.main()
