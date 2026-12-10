"""Regenerate fixtures/*.json (frozen telemetry per scenario, no AI actions applied).

Usage: python scripts/export_fixtures.py
Fixtures are the shared contract examples: every track can build/test against them
without importing anyone else's code. tests/test_contract.py fails if they drift.
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import simulator as sim  # noqa: E402

OUT = pathlib.Path(__file__).resolve().parent.parent / "fixtures"
FIXED_TS = "2026-12-12T00:00:00+00:00"


def build() -> dict[str, dict]:
    out = {}
    sim.reset()
    out["healthy"] = sim.get_snapshot()
    for name, faults in sim.JUDGE_SCENARIOS.items():
        sim.reset()
        for fault, link in faults:
            sim.inject_fault(fault, link)
        out[name.lower().replace("/", "_").replace(" ", "_")] = sim.get_snapshot()
    sim.reset()
    for snap in out.values():
        snap["timestamp"] = FIXED_TS
    return out


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for key, snap in build().items():
        (OUT / f"{key}.json").write_text(json.dumps(snap, indent=2) + "\n")
        print("wrote", OUT / f"{key}.json")
