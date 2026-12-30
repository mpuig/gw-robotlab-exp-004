"""Audit the saved pilot without running any additional simulations."""

import csv
import hashlib
import io
import json
from pathlib import Path
import unittest

import numpy as np

from compare import VERSIONS, rows

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"


class PilotResults(unittest.TestCase):
    def test_pairs(self):
        pairs = list(rows(OUT))
        self.assertEqual(len(pairs), 32)
        text = io.StringIO()
        writer = csv.DictWriter(text, fieldnames=list(pairs[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(pairs)
        self.assertEqual(text.getvalue(), (OUT / "pairs.csv").read_text())

    def test_tapes_and_tilt(self):
        tapes = list((OUT / "original/episodes").glob("*.npz"))
        self.assertEqual(len(tapes), 16)
        for tape in tapes:
            with np.load(tape) as original:
                for version in VERSIONS:
                    for mode in ("native", "fixed"):
                        with np.load(OUT / version / mode / tape.name) as trace:
                            actions = trace["actions"]
                            if version == VERSIONS[0]:
                                np.testing.assert_array_equal(
                                    original["qpos"], trace["qpos"], strict=True
                                )
                            if version == VERSIONS[0] or mode == "fixed":
                                np.testing.assert_array_equal(
                                    original["actions"][: len(actions)],
                                    actions,
                                    strict=True,
                                )
                            tilt = np.zeros(2)
                            for action, ctrl in zip(
                                actions, trace["ctrl"], strict=True
                            ):
                                tilt = np.clip(
                                    tilt + np.clip(action, -1, 1) * 0.02, -0.25, 0.25
                                )
                                np.testing.assert_array_equal(tilt, ctrl, strict=True)

    def test_provenance(self):
        for version in VERSIONS:
            runtime = json.loads((OUT / version / "verified.json").read_text())[
                "runtime"
            ]
            for name, sha in runtime["scripts"].items():
                self.assertEqual(
                    hashlib.sha256((HERE / name).read_bytes()).hexdigest(), sha
                )
            self.assertEqual(runtime["torch_threads"], [1, 1])


if __name__ == "__main__":
    unittest.main()
