"""Enumerate sign errors after ideal alignment, in units of d = 0.02."""

from __future__ import annotations

from itertools import combinations, product
from statistics import median


def main() -> None:
    hits = [0, 0, 0]
    for signs in product((-1, 1), repeat=6):
        a, b = signs[:3], signs[3:]
        temporal = [x != y for x, y in zip(a, b)]
        left = [x != y for x, y in combinations(a, 2)]
        right = [x != y for x, y in combinations(b, 2)]
        for k, sample in enumerate((temporal, left, left + right)):
            hits[k] += median(sample) > 0
    assert hits == [32, 48, 36]
    print("Positive medians in 64 scenarios (time, one endpoint, both):", hits)


if __name__ == "__main__":
    main()
