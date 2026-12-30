"""One persistent engine. Input is a sequence of synchronous requests, not timed IPC."""

import hashlib
import json
import sys
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter_ns

import mujoco as mj
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import check, environment


def sample(case, timed):
    times = {}

    @contextmanager
    def measure(key):
        if not timed:
            yield
            return
        start = perf_counter_ns()
        yield
        times[key] = (perf_counter_ns() - start) / 1e9

    with measure("compile_s"):
        compiled = mj.MjModel.from_xml_string(case.xml)
    model = case.model
    check(compiled.opt.timestep == model.opt.timestep == 0.002, "clock")
    data = case.reset(measure)
    with measure("fixed_s"):
        for command in case.controls:
            data.ctrl[:] = command
            mj.mj_step(model, data, nstep=case.stride)
    steps = len(case.controls) * case.stride
    check(
        not data.warning.number.any() and np.isfinite(data.qacc).all(), "fixed physics"
    )
    case.check_final(data)
    result = case.live(measure)
    case.components(measure)
    path = Path("trace.npz")
    with measure("write_s"):
        path.write_bytes(case.payload)
    with measure("read_s"):
        contents = path.read_bytes()
    check(contents == case.payload, "I/O mismatch")
    path.unlink()
    return dict(seconds=times, fixed_steps=steps, live=result)


def main(task, side):
    messages = []
    mj.set_mju_user_warning(messages.append)
    runtime = environment(task, side)
    if task == "maze":
        from maze_case import Maze

        case = Maze(runtime)
    else:
        from workcell_case import Workcell

        case = Workcell(runtime)
    runtime.update(
        io_bytes=len(case.payload),
        controls_sha256=hashlib.sha256(case.controls.tobytes()).hexdigest(),
    )
    try:
        for line in sys.stdin:
            request = line.strip()
            check(request in ("warmup", "sample"), "request")
            row = sample(case, request == "sample")
            check(not messages, str(messages))
            if request == "warmup":
                row["runtime"] = runtime
            print(json.dumps(row, allow_nan=False), flush=True)
    finally:
        case.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
