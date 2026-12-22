"""P5-01. Run the P6 checker against disposable copies of both references."""

from __future__ import annotations

import runpy
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent


class ReferenceTest(unittest.TestCase):
    def test_never_repair_references(self) -> None:
        main = runpy.run_path(str(HERE / "check.py"))["main"]
        for name in ("sources.json", "tables.tex"):
            for missing in (True, False):
                with (
                    self.subTest(name=name, missing=missing),
                    TemporaryDirectory() as tmp,
                ):
                    folder = Path(tmp)
                    for file in ("sources.json", "tables.tex"):
                        if file != name:
                            (folder / file).write_bytes((HERE / file).read_bytes())
                        elif not missing:
                            (folder / file).write_bytes(b"{}")
                    main.__globals__["HERE"] = folder
                    before = {f.name: f.read_bytes() for f in folder.iterdir()}
                    with self.assertRaisesRegex(
                        FileNotFoundError if missing else ValueError, name
                    ):
                        main()
                    self.assertEqual(
                        before, {f.name: f.read_bytes() for f in folder.iterdir()}
                    )


if __name__ == "__main__":
    unittest.main()
