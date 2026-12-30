"""Synthetic tests: no real engines, no timing samples."""

import io
import json
import unittest
from contextlib import contextmanager, redirect_stdout
from unittest.mock import patch

import run
from report import table


class BenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.report = dict(
            source="3.17.0",
            target="4.2.0",
            workers=1,
            clock={"monotonic": True},
            cpu="test",
            os="test",
            start_utc="test",
        )
        with patch.object(run, "engine", self.fake), redirect_stdout(io.StringIO()):
            for task in run.CASES:
                self.report[task] = run.run_task(task, 5, None)

    @contextmanager
    def fake(self, task, side, folder):
        values = iter([1, 2, 3, 4, 5] if side == "source" else [1, 10, 6, 4, 15])

        def request(name):
            self.calls.append((task, side, name))
            case = run.CASES[task].copy()
            row = dict(live=case, fixed_steps=case["episode_steps"], seconds={})
            if name == "warmup":
                row["runtime"] = dict(
                    native="3.17.0" if side == "source" else "4.2.0",
                    threads=dict.fromkeys(run.THREADS, "1"),
                    builds={},
                    packages={},
                    render={},
                )
            else:
                keys = "compile_s reset_s live_s fixed_s inference_s evaluation_s write_s read_s".split()
                if task == "workcell":
                    keys.append("render_s")
                row["seconds"] = dict.fromkeys(keys, next(values))
            return row

        yield request

    def test_schedule(self):
        for task in run.CASES:
            calls = [(s, n) for t, s, n in self.calls if t == task]
            self.assertEqual(calls[:2], [("source", "warmup"), ("target", "warmup")])
            self.assertEqual(
                calls[2:],
                [
                    (s, "sample")
                    for s in ("source", "target", "target", "source") * 2
                    + ("source", "target")
                ],
            )

    def test_paired_ratios_rates_and_range(self):
        m = self.report["workcell"]["metrics"]
        self.assertEqual(m["fixed_s"]["target_over_source"], [1, 5, 2, 1, 3])
        self.assertEqual(
            m["fixed_s"]["summary"]["target_over_source"], dict(median=2, min=1, max=5)
        )
        self.assertEqual(m["fixed_steps_per_s"]["source"][0], 4000)
        self.assertEqual(m["fixed_sim_s_per_wall_s"]["source"][0], 8)
        self.assertEqual(m["fixed_steps_per_s"]["target_over_source"][1], 0.2)
        self.assertIn(
            "fixed-S-1000-ppo_maze", table(json.loads(json.dumps(self.report)))
        )

    def test_reject_corrupt_results(self):
        for key, value in [("verdict", "fall"), ("episode_steps", 1560)]:
            with self.subTest(key=key):
                row = self.report["maze"]["pairs"][0]["target"]
                with (
                    patch.dict(row["live"], {key: value}),
                    self.assertRaises(ValueError),
                ):
                    table(self.report)
        task = self.report["workcell"]
        for obj, key, value in [
            (task, "pairs", task["pairs"][:-1]),
            (task["pairs"][1], "order", list(run.SIDES)),
            (task["pairs"][0]["source"], "fixed_steps", 3999),
            (task["pairs"][0]["source"]["seconds"], "fixed_s", 0),
            (task["pairs"][0]["source"]["seconds"], "fixed_s", float("nan")),
            (task["warmups"]["source"], "seconds", {"compile_s": 1}),
            (task, "metrics", {}),
        ]:
            with (
                self.subTest(key=key),
                patch.dict(obj, {key: value}),
                self.assertRaises(ValueError),
            ):
                table(self.report)


if __name__ == "__main__":
    unittest.main()
