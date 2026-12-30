"""Check the public evidence with Python and NumPy only. See README.md."""

import json
import unittest

from analyze import MODES, VERSIONS, endpoint, read_csv, summary
from pins import HERE, PILOT, PINS, sha

RESULTS = HERE / "results"


class EndpointTests(unittest.TestCase):
    def test_censoring_and_tape_lengths(self):
        ref = dict(commands=30, outcome="goal")
        for mode, n in [("fixed", 29), ("fixed", 31), ("native", 30)]:
            with self.assertRaises(ValueError):
                endpoint(mode, ref, dict(commands=n, outcome="censored"))
        with self.assertRaises(ValueError):
            endpoint("fixed", ref, dict(commands=31, outcome="goal"))
        self.assertEqual(
            endpoint("fixed", ref, dict(commands=30, outcome="censored")),
            dict(verdict="censored", delta_commands=None, delta_s=None),
        )

    def test_only_shared_events_have_times(self):
        for a, b, verdict in [
            ("goal", "fall", "loss"),
            ("timeout", "goal", "gain"),
            ("timeout", "fall", "changed failure"),
        ]:
            self.assertEqual(
                endpoint(
                    "native",
                    dict(commands=1500, outcome=a),
                    dict(commands=500, outcome=b),
                ),
                dict(verdict=verdict, delta_commands=None, delta_s=None),
            )
        self.assertEqual(
            endpoint(
                "native",
                dict(commands=50, outcome="fall"),
                dict(commands=53, outcome="fall"),
            ),
            dict(verdict="unchanged", delta_commands=3, delta_s=0.06),
        )


class FullResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pins = json.loads(PINS.read_text())
        cls.rows = read_csv(RESULTS / "pairs.csv")
        cls.hashes = read_csv(RESULTS / "hashes.csv")
        cls.meta = json.loads((RESULTS / "provenance.json").read_text())

    def test_coverage(self):
        cases = {n.removesuffix(".npz") for n in self.pins["episodes"]}
        self.assertEqual(len(cases), 2004)
        self.assertEqual(len({n.rsplit("-", 1)[0] for n in cases}), 501)
        self.assertCountEqual(cases, [r["case"] for r in self.hashes])
        self.assertCountEqual(
            [(n, m) for n in cases for m in MODES],
            [(r["case"], r["mode"]) for r in self.rows],
        )
        for row in self.hashes:
            self.assertEqual(row["ref_native"], row["ref_fixed"])
            for k, value in row.items():
                if k != "case":
                    self.assertRegex(value, "^[0-9a-f]{64}$")

    def test_endpoints_and_prefixes(self):
        for r in self.rows:
            a, b = int(r["ref_commands"]), int(r["target_commands"])
            x, y = r["ref_outcome"], r["target_outcome"]
            self.assertEqual(int(r["aligned_commands"]), min(a, b))
            self.assertEqual(int(r["aligned_states"]), min(a, b) + 1)
            self.assertEqual(r["time_bytes_equal"], "True")
            if r["mode"] == "fixed":
                self.assertLessEqual(b, a)
                for k in ["actions", "ctrl"]:
                    self.assertEqual(r[k + "_bytes_equal"], "True")
                    self.assertEqual(int(r[k + "_unequal"]), 0)
            if y == "censored":
                self.assertEqual((r["mode"], b, r["verdict"]), ("fixed", a, "censored"))
                self.assertLess(b, 1500)
            if x == y:
                self.assertEqual(r["verdict"], "unchanged")
                self.assertEqual(int(r["delta_commands"]), b - a)
                self.assertAlmostEqual(float(r["delta_s"]), (b - a) / 50)
            else:
                self.assertEqual((r["delta_commands"], r["delta_s"]), ("", ""))
                if y != "censored":
                    self.assertEqual(
                        r["verdict"],
                        "gain"
                        if y == "goal"
                        else "loss"
                        if x == "goal"
                        else "changed failure",
                    )
            for label, n, status in [("ref", a, x), ("target", b, y)]:
                self.assertTrue(0 < n <= 1500)
                self.assertLess(abs(float(r[label + "_seconds"]) - n / 50), 1e-8)
                self.assertEqual(float(r[label + "_margin_mm"]) > 0, status == "goal")
                if status == "timeout":
                    self.assertEqual(n, 1500)

    def test_totals(self):
        totals = json.loads((RESULTS / "summary.json").read_text())
        for mode in MODES:
            rows = [r for r in self.rows if r["mode"] == mode]
            self.assertEqual(totals[mode], json.loads(json.dumps(summary(rows))))
            self.assertEqual(totals[mode]["ref_commands"], 1605400)

    def test_pilot_overlap(self):
        pilot = read_csv(PILOT / "results/pairs.csv")
        self.assertEqual(len(pilot), 32)
        for r in pilot:
            self.assertIn(r, self.rows)
        hashes = {r["case"]: r for r in self.hashes}
        for label, v in zip(["ref", "target"], VERSIONS, strict=True):
            inventory = json.loads(
                (PILOT / "results" / v / "verified.json").read_text()
            )
            for key, record in inventory["episodes"].items():
                mode, name = key.split("/")
                self.assertEqual(
                    hashes[name[:-4]][label + "_" + mode], record["sha256"]
                )

    def test_provenance(self):
        for name, digest in self.pins["pilot"].items():
            self.assertEqual(sha(PILOT / name), digest)
        self.assertEqual(sha(HERE / "analyze.py"), self.meta["analyze_sha256"])
        self.assertEqual(self.meta["audit"][-1], "Report verified.")
        for v in VERSIONS:
            runtime = self.meta[v]["runtime"]
            self.assertEqual((runtime["native"], runtime["package"]), (v, v))
            self.assertEqual(runtime["torch_threads"], [1, 1])
            self.assertEqual(runtime["inputs"]["inputs.json"], sha(PINS))
            for file, digest in runtime["scripts"].items():
                self.assertEqual(sha(HERE / file), digest)


if __name__ == "__main__":
    unittest.main()
