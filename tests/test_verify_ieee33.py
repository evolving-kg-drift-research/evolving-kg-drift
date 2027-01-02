"""Check the public evidence independently of any private P7 run."""

from __future__ import annotations

from scripts.verify_ieee33 import verify


def test_ieee33_public_evidence() -> None:
    verify()
