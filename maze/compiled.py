"""Expand the observed compile-time inertia and contact-option differences. No steps."""

import json
import sys
from pathlib import Path

from pilot import REF, ev, mj, model_info, np, require, save

folder = Path(sys.argv[1]) / mj.__version__
inventory = json.loads((folder / "verified.json").read_text())["models"]
extra = {}
for board, expected in inventory.items():
    model = ev.environment(board, "zero", False).model
    require(model_info(model, board) == expected, board)
    if mj.__version__ == REF:
        mixing = {"geom_solmix_unique": np.unique(model.geom_solmix).tolist()}
    else:
        mixing = {
            "fricmix": mj.mjtFricMix(model.opt.fricmix).name,
            "solmix": mj.mjtSolMix(model.opt.solmix).name,
        }
    extra[board] = dict(
        mixing=mixing,
        body_inertia=model.body_inertia.tolist(),
        body_ipos=model.body_ipos.tolist(),
        body_iquat=model.body_iquat.tolist(),
    )
save(folder / "compiled.json", extra)
