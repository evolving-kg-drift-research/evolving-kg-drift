"""Consume each completed replay in locked KG order. All exports are exclusive."""

from __future__ import annotations

import time
import zipfile

import diagnose
import power
import relations
import scores
from locks import DATA, OUT

if __name__ == "__main__":
    for ds in DATA:
        path = OUT / f"{ds}_replay.npz"
        deadline = time.monotonic() + 1800
        while not zipfile.is_zipfile(path):
            if time.monotonic() > deadline:
                raise TimeoutError(path)
            time.sleep(5)
        scores.run(ds)
        relations.run(ds)
        diagnose.run(ds)
    power.run()
