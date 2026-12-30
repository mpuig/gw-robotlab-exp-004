"""Serial paired timing. Only one engine at a time receives a request."""

import argparse
import hashlib
import json
import math
import os
import platform
import subprocess
import tempfile
import time
from contextlib import ExitStack, contextmanager
from datetime import datetime, timezone
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE = ROOT / "runs/benchmark-dev"
SIDES = ("source", "target")
THREADS = (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "VECLIB_MAXIMUM_THREADS",
    "NUMEXPR_NUM_THREADS",
)
CASES = {
    "workcell": dict(
        case="S020-nominal",
        verdict="completed_missed",
        M=True,
        D=False,
        commands=800,
        episode_steps=4000,
        settlement_steps=250,
    ),
    "maze": dict(
        case="fixed-S-1000-ppo_maze",
        verdict="goal",
        commands=157,
        episode_steps=1570,
        settlement_steps=0,
    ),
}


def order(i):
    return SIDES if i % 2 == 0 else SIDES[::-1]


def validate(task, row, warmup=False):
    if row["live"] != CASES[task] or row["fixed_steps"] != CASES[task]["episode_steps"]:
        raise ValueError(f"Unexpected {task} verdict or step count")
    keys = {
        "compile_s",
        "reset_s",
        "live_s",
        "fixed_s",
        "inference_s",
        "evaluation_s",
        "write_s",
        "read_s",
    }
    if task == "workcell":
        keys.add("render_s")
    if warmup:
        keys.clear()
    times = row["seconds"]
    if times.keys() != keys or not all(
        math.isfinite(t) and t > 0 for t in times.values()
    ):
        raise ValueError("Invalid timing sample")


def stats(values):
    return dict(median=median(values), min=min(values), max=max(values))


def summarize(task, pairs, count):
    if len(pairs) != count:
        raise ValueError("Missing pair")
    series = {}
    for i, pair in enumerate(pairs):
        if pair["pair"] != i + 1 or pair["order"] != list(order(i)):
            raise ValueError("Invalid pair order")
        for side in SIDES:
            row = pair[side]
            validate(task, row)
            values = row["seconds"].copy()
            rate = row["fixed_steps"] / values["fixed_s"]
            values.update(fixed_steps_per_s=rate, fixed_sim_s_per_wall_s=rate * 0.002)
            for key, v in values.items():
                series.setdefault(key, {"source": [], "target": []})[side].append(v)
    for data in series.values():
        data["target_over_source"] = [
            b / a for a, b in zip(data["source"], data["target"], strict=True)
        ]
        data["summary"] = {k: stats(v) for k, v in data.items()}
    return series


@contextmanager
def engine(task, side, folder):
    env_dir = (
        BASE / f"maze-{side}"
        if task == "maze"
        else ROOT / f"workcell/.runtime/001-{side}"
    )
    cmd = [env_dir / "bin/python", "-I", "-B", HERE / "worker.py", task, side]
    env = {
        **os.environ,
        **dict.fromkeys(THREADS, "1"),
        "TMPDIR": folder,
        "HOME": folder,
        "XDG_CACHE_HOME": folder / "cache",
        "MPLCONFIGDIR": folder / "mpl",
        "TORCH_HOME": folder / "torch",
    }
    with subprocess.Popen(
        cmd,
        text=True,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        env=env,
        cwd=folder,
    ) as p:

        def request(name):
            print(name, file=p.stdin, flush=True)
            line = p.stdout.readline()
            if not line:
                raise RuntimeError(f"{task} {side} failed during {name}")
            row = json.loads(line)
            validate(task, row, warmup=name == "warmup")
            return row

        try:
            yield request
        finally:
            p.stdin.close()
        if p.wait():
            raise RuntimeError(f"{task} {side} failed on exit")


def validate_warmups(task, warmups):
    for side, version in zip(SIDES, ("3.17.0", "4.2.0"), strict=True):
        row = warmups[side]
        validate(task, row, warmup=True)
        runtime = row["runtime"]
        if runtime["native"] != version or runtime["threads"] != dict.fromkeys(
            THREADS, "1"
        ):
            raise ValueError("Engine or thread mismatch")
    a, b = [warmups[s]["runtime"] for s in SIDES]
    for key in (
        "controls_sha256",
        "io_bytes",
        "python",
        "threads",
        "torch_build",
        "torch_dtype",
        "torch_threads",
    ):
        if a.get(key) != b.get(key):
            raise ValueError("Mismatched " + key)

    def shared(runtime):
        return {
            k: v for k, v in runtime["packages"].items() if not k.startswith("mujoco")
        }

    if shared(a) != shared(b):
        raise ValueError("Mismatched dependencies")
    for name, digest in a["builds"].items():
        if (
            name.startswith(("python", "_multiarray"))
            and b["builds"].get(name) != digest
        ):
            raise ValueError("Mismatched " + name)
    if task == "workcell" and a["render"] != b["render"]:
        raise ValueError("Mismatched renderer")


def run_task(task, count, folder):
    warmups, workers, pairs = {}, {}, []
    with ExitStack() as stack:
        for side in SIDES:
            workers[side] = stack.enter_context(engine(task, side, folder))
            warmups[side] = workers[side]("warmup")
        validate_warmups(task, warmups)
        for i in range(count):
            print(task, i + 1, *order(i), flush=True)
            pair = dict(pair=i + 1, order=list(order(i)))
            for side in order(i):
                pair[side] = workers[side]("sample")
            pairs.append(pair)
    return dict(warmups=warmups, pairs=pairs, metrics=summarize(task, pairs, count))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--smoke", action="store_true", help="One disposable pair per task; no report"
    )
    group.add_argument(
        "--measure",
        metavar="NAME",
        help="Five pairs; save NAME.json under runs/benchmark-dev",
    )
    args = parser.parse_args()
    if args.measure is not None:
        if not args.measure.replace("-", "").replace("_", "").isalnum():
            parser.error("Use a simple output name")
        out = BASE / (args.measure + ".json")
        if out.exists():
            parser.error("Choose a fresh output name")
    clock = time.get_clock_info("perf_counter")
    if not clock.monotonic:
        raise RuntimeError("Monotonic clock required")
    report = dict(
        start_utc=datetime.now(timezone.utc).isoformat(),
        os=platform.platform(),
        machine=platform.machine(),
        cpu=subprocess.check_output(
            ["sysctl", "-n", "machdep.cpu.brand_string"], text=True
        ).strip(),
        logical_cpus=os.cpu_count(),
        clock=vars(clock),
        workers=1,
        source="3.17.0",
        target="4.2.0",
        scripts={
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(HERE.glob("*.py")) + [HERE / "setup.sh"]
        },
    )
    for task in CASES:
        with tempfile.TemporaryDirectory(dir=BASE) as folder:
            report[task] = run_task(task, 1 if args.smoke else 5, Path(folder))
    if args.smoke:
        print("Smoke passed; samples discarded.")
    else:
        with out.open("x") as f:
            json.dump(report, f, indent=2, allow_nan=False)
            f.write("\n")
        print(out.relative_to(ROOT))


if __name__ == "__main__":
    main()
