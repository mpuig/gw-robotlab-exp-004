"""Audit raw traces, compare every shared sample, and export compact evidence."""

import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

from compare import VERSIONS, compare, require, trace
from pins import HERE, PILOT, PINS, SOURCE, sha

MODES = ("native", "fixed")


def read_csv(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path, rows):
    with path.open("x", newline="") as f:
        writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def check_meta(raw, version, cases):
    folder = raw / version
    meta = json.loads((folder / "verified.json").read_text())
    runtime = meta["runtime"]
    require(runtime["package"] == runtime["native"] == version, version)
    require(runtime["inputs"] == {"inputs.json": sha(PINS)}, "inputs")
    for file, digest in runtime["scripts"].items():
        require(sha(HERE / file) == digest, file)
    expected = {f"{m}/{f}" for m in MODES for f in cases}
    require(
        meta["episodes"].keys()
        == expected
        == {str(p.relative_to(folder)) for p in folder.glob("*/*.npz")},
        version,
    )
    require(meta["resets"].keys() == cases, "resets")
    return meta


def endpoint(mode, left, right):
    x, y = left["outcome"], right["outcome"]
    a, b = left["commands"], right["commands"]
    require(
        x in ("goal", "fall", "timeout")
        and y in ("goal", "fall", "timeout", "censored"),
        "status",
    )
    require(mode != "fixed" or b <= a, "padded tape")
    if y == "censored":
        require(mode == "fixed" and a == b < 1500, "not an exhausted tape")
        verdict = "censored"
    elif x == y:
        verdict = "unchanged"
    elif y == "goal":
        verdict = "gain"
    elif x == "goal":
        verdict = "loss"
    else:
        verdict = "changed failure"
    return dict(
        verdict=verdict,
        delta_commands=b - a if x == y else None,
        delta_s=(b - a) * 0.02 if x == y else None,
    )


def pair(raw, meta, case, mode):
    key = f"{mode}/{case}.npz"
    left, right = [m["episodes"][key] for m in meta]
    a, b = [trace(raw, v, key, m) for v, m in zip(VERSIONS, meta, strict=True)]
    row = dict(case=case, mode=mode, **endpoint(mode, left, right))
    for label, episode in [("ref", left), ("target", right)]:
        row.update({label + "_" + k: v for k, v in episode.items() if k != "sha256"})
    return row | compare(a, b, mode)


def summary(rows):
    result = dict(pairs=len(rows), missing=0, invalid=0)
    for key in [
        "ref_commands",
        "target_commands",
        "aligned_commands",
        "aligned_states",
    ]:
        result[key] = sum(int(r[key]) for r in rows)
    for key in ["ref_outcome", "target_outcome", "verdict"]:
        result[key] = dict(Counter(r[key] for r in rows))
    result["transitions"] = dict(
        Counter(r["ref_outcome"] + "->" + r["target_outcome"] for r in rows)
    )
    result["shared_delta_commands"] = {
        outcome: dict(
            sorted(
                Counter(
                    int(r["delta_commands"])
                    for r in rows
                    if r["ref_outcome"] == r["target_outcome"] == outcome
                ).items()
            )
        )
        for outcome in ["goal", "fall", "timeout"]
    }
    result["unequal"] = {}
    for field in rows[0]:
        if field.endswith("_unequal"):
            counts = [int(r[field]) for r in rows]
            result["unequal"][field.removesuffix("_unequal")] = dict(
                pairs=sum(map(bool, counts)), samples=sum(counts)
            )
    result["peaks"] = {}
    for field in rows[0]:
        if field.endswith(("_max_l2", "_max_rad")):
            peak = max(rows, key=lambda r: float(r[field]))
            value = float(peak[field])
            result["peaks"][field] = dict(
                value=value, case=peak["case"] if value else None
            )
    return result


def main(raw, dest):
    pins = json.loads(PINS.read_text())
    for name, digest in pins["pilot"].items():
        require(sha(PILOT / name) == digest, name)
    cases = pins["episodes"].keys()
    require(len(cases) == 2004, "case count")
    results = SOURCE / "evidence/results.csv"
    require(sha(results) == pins["source"]["evidence/results.csv"], "published CSV")
    meta = [check_meta(raw, v, cases) for v in VERSIONS]
    ref, target = meta
    require(ref["resets"] == target["resets"], "cross-version resets")
    pairs, hashes = [], []
    for original in read_csv(results):
        case = "{board}-{start}-{seed}-{model}".format(**original)
        reset = ref["resets"][case + ".npz"]
        require(reset["scenario"] == original["initial_sha256"], case)
        row = dict(
            case=case,
            reset=hashlib.sha256(
                json.dumps(reset, sort_keys=True).encode()
            ).hexdigest(),
        )
        for mode in MODES:
            p = pair(raw, meta, case, mode)
            require(
                p["ref_commands"] == int(original["steps"])
                and p["ref_outcome"] == original["outcome"],
                case,
            )
            pairs.append(p)
            for label, m in [("ref", ref), ("target", target)]:
                row[label + "_" + mode] = m["episodes"][f"{mode}/{case}.npz"]["sha256"]
        hashes.append(row)
    require(
        len(pairs) == len({(p["case"], p["mode"]) for p in pairs}) == 4008, "coverage"
    )
    dest.mkdir()
    write_csv(dest / "pairs.csv", pairs)
    write_csv(dest / "hashes.csv", hashes)
    rows = read_csv(dest / "pairs.csv")
    pilot = read_csv(PILOT / "results/pairs.csv")
    require(len(pilot) == 32 and all(p in rows for p in pilot), "pilot overlap")
    audit = (raw / "audit.log").read_text().splitlines()
    require(audit[-1] == "Report verified.", "EXP-000 audit")
    provenance = dict(
        audit=audit, pilot_rows_matched=len(pilot), analyze_sha256=sha(Path(__file__))
    )
    for v, m in zip(VERSIONS, meta, strict=True):
        provenance[v] = dict(
            runtime=m["runtime"],
            models=m["models"],
            verified_sha256=sha(raw / v / "verified.json"),
        )
    totals = {mode: summary([r for r in rows if r["mode"] == mode]) for mode in MODES}
    for name, data in [("provenance", provenance), ("summary", totals)]:
        (dest / (name + ".json")).write_text(
            json.dumps(data, indent=2, allow_nan=False) + "\n"
        )
    print("Verified 8016 traces, 4008 pairs, 32 exact pilot rows.")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
