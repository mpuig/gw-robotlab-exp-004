"""Audit retained traces without stepping and generate or check compact public evidence."""

import csv
import io
import json
import sys
from types import SimpleNamespace
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rollout as run
import gate as g
from gate import ROOT, HERE, np, require, read, sha
import compare
import trace_check

STAGES = ("source", "target")


@lru_cache
def report(task, stage):
    folder = ROOT / f"{task}-{stage}"
    data = read(folder / "report.json")
    pilot = read(g.PILOT / "evidence" / folder.name / "report.json")
    require(
        data["seal"] == sha(run.SEAL) and list(data["cases"]) == run.keys(task),
        "roster or lock",
    )
    require(all(data[k] == pilot[k] for k in ("model", "environment")), "pilot parity")
    return data


def native_state(a, model):
    order = sorted(model["flags"], key=model["flags"].get)
    return np.column_stack([a[k] for k in order if model["schema"]["fields"][k]])


def inspect(task, stage, case, key):
    mode, sid, arm = key.split("-")
    data = report(task, stage)
    row = data["cases"][key]
    result = row["result"]
    require(
        result["valid"]
        and result["scenario"] == sid
        and result["offset_mm"] == case["offset_mm"]
        and result["controller"] == (arm if task == "001" else "nominal"),
        "case identity",
    )
    a = compare.trace(ROOT / f"{task}-{stage}", data, key)
    raw = native_state(a, data["model"])
    require(
        np.isfinite(raw).all()
        and not a["mjSTATE_QFRC_APPLIED"].any()
        and not a["mjSTATE_XFRC_APPLIED"].any(),
        "integration",
    )
    if mode == "shared" or stage == "source":
        require(run.pf.digest(raw[0]) == data["shared"][sid], "shared start")
    for name, digest in row["array_sha256"].items():
        require(
            run.pf.digest(raw if name == "states" else a[name]) == digest,
            "array digest",
        )
    q = a["mjSTATE_QPOS"]
    np.testing.assert_array_equal(a["tcp"], q[:, [1, 0, 2]])
    np.testing.assert_array_equal(a["opening"], q[:, 3] + q[:, 4])
    np.testing.assert_array_equal(a["block_pos"], q[:, 5:8])
    np.testing.assert_array_equal(a["inside"], trace_check._inside(q))
    np.testing.assert_allclose(
        abs((a["block_quat"] * q[:, 8:12]).sum(axis=1)), 1, rtol=0, atol=1e-12
    )
    audited = compare.audit(a, row)
    expected = trace_check._events(
        sid, a["inside"], audited["M_tick"], audited["D_tick"]
    )
    require(
        row["events"] == expected
        and result["motion_timeout"] == (not audited["M"])
        and result["delivery_timeout"] == (not audited["D"]),
        "ordered events or timeout",
    )
    if stage == "source":
        with np.load(g.archive_path(task, sid, arm)) as ref:
            for name in ref:
                require(
                    row["array_sha256"][name] == run.pf.digest(ref[name]),
                    "original array",
                )
    return a, audited, row


def difference(a, b):
    d = compare.difference(a, b)
    ticks = d.pop("first_unequal_tick")
    d.pop("max_abs_component")
    for k, t in ticks.items():
        if k in (
            "actions",
            "ticks",
            "action_ticks",
            "phase",
            "mjSTATE_TIME",
            "mjSTATE_CTRL",
            "mjSTATE_QFRC_APPLIED",
            "mjSTATE_XFRC_APPLIED",
        ):
            require(t is None, "unexpected input or clock drift")
        else:
            d["first_" + k.removeprefix("mjSTATE_").lower() + "_tick"] = t
    return d


def settlement(sid, case, a, b):
    row = dict(
        id=sid,
        offset_mm=case["offset_mm"],
        block_distance_m=float(np.linalg.norm(b["block_pos"][0] - a["block_pos"][0])),
    )
    for field in ("qpos", "qvel", "warmstart"):
        k = "mjSTATE_" + field.upper()
        row["max_abs_" + field] = float(np.max(abs(b[k][0] - a[k][0])))
    return row


def compare_start(job):
    task, case = job
    sid = case["id"]
    rows = []
    settled = None
    native = {}
    for mode in run.modes(task):
        initial = {}
        for arm in case["order"]:
            key = f"{mode}-{sid}-{arm}"
            row = dict(
                task=task,
                mode=mode,
                suite="diagnostic" if arm == "REPLAY" else case["suite"],
                id=sid,
                offset_mm=case["offset_mm"],
                anchor=case.get("anchor"),
                delta_mm=case.get("delta_mm"),
                arm=arm,
            )
            traces = []
            events = []
            for stage in STAGES:
                a, verified, record = inspect(task, stage, case, key)
                start = native_state(a, report(task, stage)["model"])[0]
                np.testing.assert_array_equal(
                    start, initial.setdefault(stage, start.copy())
                )
                if arm == "REPLAY" or (mode == "native" and stage == "source"):
                    other = key.replace("REPLAY", "BASELINE").replace(
                        "native", "shared"
                    )
                    require(
                        record["array_sha256"]
                        == report(task, stage)["cases"][other]["array_sha256"],
                        "duplicate input parity",
                    )
                events.append(record["events"])
                traces.append(a)
                verified["transitions"] = " ".join(
                    ("+" if kind == "enter" else "-") + str(k)
                    for kind, k in verified["transitions"]
                )
                row.update({stage + "_" + k: v for k, v in verified.items()})
                row[stage + "_events"] = len(record["events"])
            for flag in ("M", "D"):
                x, y = [row[s + "_" + flag + "_tick"] for s in STAGES]
                row[flag + "_delta_ticks"] = None if x is None or y is None else y - x
            ev = compare.events(*events)
            row.update(
                same_event_types=ev["same_ordered_types"],
                max_abs_event_shift=max(map(abs, ev["tick_deltas"]))
                if ev["same_ordered_types"]
                else None,
                event_flag=ev["flagged"],
            )
            row.update(difference(*traces))
            row.update(
                target_start_effect_position_m=None, target_start_effect_angle_rad=None
            )
            if mode == "native":
                native[arm] = traces[1]
                settled = settlement(sid, case, *traces)
            elif task == "001":
                effect = compare.difference(native[arm], traces[1])
                row.update(
                    target_start_effect_position_m=effect["max_position_m"],
                    target_start_effect_angle_rad=effect["max_angle_rad"],
                )
            rows.append(row)
    return rows, settled


def csv_text(rows):
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def replacement(stage):
    # Use the original evaluation rule, including its known-case checks.
    data = report("003", stage)
    cases = g.roster("003")
    pairs = {}
    config = read(g.OLD / "manifest.json")["config"]
    for case in cases:
        sid = case["id"]
        pair = {"offset_mm": case["offset_mm"]}
        for arm in case["order"]:
            key = f"shared-{sid}-{arm}"
            row = data["cases"][key]
            pair[arm] = dict(row["result"], trace_verified=True)
            if case["suite"] == "known" and arm != "CANDIDATE":
                trace = compare.trace(ROOT / f"003-{stage}", data, key)
                ep = SimpleNamespace(
                    trace=trace, result=row["result"], events=row["events"]
                )
                pair[arm]["archive_check"] = run.pilot.verify_nominal(
                    ep,
                    g.evaluate.reference(sid),
                    g.evaluate.PINS["starts"][sid],
                    config,
                )
        pairs[sid] = pair
    reports = {}
    for suite in g.evaluate.REQUIRED_SUITES:
        ids = [c["id"] for c in cases if c["suite"] == suite]
        reports[suite] = g.evaluate.summarize(suite, ids, {k: pairs[k] for k in ids})
        require(not reports[suite]["invalid_pairs"], "invalid 003 suite")
    gate = g.evaluate.strict_gate(reports)
    if stage == "source":
        prior = read(g.LAB / "evidence/v1/audit.json")
        require(
            reports == prior["reports"] and gate == prior["gate"],
            "003 report reproduction",
        )
    return gate


def evidence():
    require(read(run.SEAL)["binding"] == run.seal(), "changed bindings")
    info = dict(seal=sha(run.SEAL), archives={}, captures={})
    for task in run.TASKS:
        gate = read(ROOT / f"{task}-archive.json")
        info["archives"][task] = dict(start=gate["start"], end=gate["end"])
        for stage in STAGES:
            r = report(task, stage)
            folder = ROOT / f"{task}-{stage}"
            info["captures"][folder.name] = dict(
                start=r["start"],
                end=r["end"],
                report_sha256=sha(folder / "report.json"),
                pilot_report_sha256=sha(
                    g.PILOT / "evidence" / folder.name / "report.json"
                ),
                episodes=len(r["cases"]),
                shared_starts=len(r["shared"]),
                max_elapsed_error_s=max(
                    v["max_elapsed_error_s"] for v in r["cases"].values()
                ),
            )
    require(
        max(x["end"] for x in info["archives"].values())
        <= read(run.SEAL)["utc"]
        <= min(report(t, "source")["start"] for t in run.TASKS),
        "archive order",
    )
    require(
        max(report(t, "source")["end"] for t in run.TASKS)
        <= min(report(t, "target")["start"] for t in run.TASKS),
        "version order",
    )
    rows, settlements = [], []
    jobs = [(t, c) for t in run.TASKS for c in g.roster(t)]
    with ProcessPoolExecutor(max_workers=3) as pool:
        for result, settled in pool.map(compare_start, jobs):
            rows.extend(result)
            if settled:
                settlements.append(settled)
    require(len(rows) == 1269 and len(settlements) == 100, "coverage")
    info["exp003_replacement"] = {s: replacement(s) for s in STAGES}
    return {
        "cases.csv": csv_text(rows),
        "settlement.csv": csv_text(settlements),
        "verification.json": json.dumps(info, indent=2, allow_nan=False) + "\n",
    }


if __name__ == "__main__":
    require(sys.argv[1:] in ([], ["--write"]), "usage: audit.py [--write]")
    for name, text in evidence().items():
        if sys.argv[1:]:
            with (HERE / name).open("x") as f:
                f.write(text)
        else:
            require((HERE / name).read_text() == text, name)
    print("Verified 1,269 paired rollouts, including three diagnostics.")
