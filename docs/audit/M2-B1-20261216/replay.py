"""Forensic replay of b1_dev_screen_20261215_v1. Only the set traversal is fixed."""
from __future__ import annotations

import inspect
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "research_notes/M2-B5-20261213/measurement"))
import b1_contract as contract  # noqa: E402
import verify_b1  # noqa: E402

RUN = ROOT / "outputs/b1_dev_screen_20261215_v1"
BINDING = "000c7c03e8ce4354ffeb822d422b18e1852cd1522cbd77df5bed667fe0c7a43e"
ORDER = ("works_at", "integrated_into", "based_on", "version_of", "developed_by",
         "acquired_by", "succeeded_by", "released_by", "invested_in", "partners_with")


def ordered(keys: dict) -> list[str]:
    result = [name for name in ORDER if name in keys]
    contract.check(set(result) == set(keys) and len(result) == len(keys), "Unexpected relations")
    return result


def replay() -> dict:
    _, binding = contract.inputs()
    contract.check(binding["config_hash"] == BINDING, "Historical binding mismatch")
    module = contract.a
    original = module.build_50pct_intervention_graph
    source = inspect.getsource(original)
    line = "    for r in syn_by_rel:"
    contract.check(source.count(line) == 1, "Generator mismatch")
    # Compile only the hash-bound local function, never any artifact contents.
    namespace = dict(vars(module), ordered=ordered)
    exec(compile(source.replace(line, "    for r in ordered(syn_by_rel):"),
                 "<B1 explicit relation order>", "exec"), namespace)
    module.build_50pct_intervention_graph = namespace[original.__name__]
    try:
        return verify_b1.verify(RUN)
    finally:
        module.build_50pct_intervention_graph = original


if __name__ == "__main__":
    print(json.dumps(replay()))
