"""Host-only paired sampling for the identity row mapping of A1 train_worker."""

from __future__ import annotations

from collections.abc import Iterator
from random import Random
from typing import Any

import numpy as np
from run_a1_screening import SplitStream

Edge = tuple[int, int, int]
Graph = tuple[int, list[Edge]]


def _pick(
    edge: Edge, head: bool, n: int, positive: set[Edge], words: list[int], draw: Random
) -> int:
    # Random._randbelow(n) uses the high n.bit_length() bits of each MT word.
    # Rejected out-of-range words do NOT count toward the 100 filtered trials.
    h, r, t = edge
    shift = 32 - n.bit_length()
    i = attempts = 0
    while attempts < 100:
        if i == len(words):
            words.append(draw.getrandbits(32))
        c = words[i] >> shift
        i += 1
        if c >= n:
            continue
        attempts += 1
        if head:
            if c != h and (c, r, t) not in positive:
                return c
        elif c != t and (h, r, c) not in positive:
            return c
    return -1


def windows(
    pair: tuple[Graph, Graph], seed: int, domain: str, epochs: int, width: int
) -> Iterator[tuple[int, np.ndarray]]:
    """Match flat proposal index across graphs even when epoch boundaries differ."""
    if not 0 < width <= epochs or len(pair) != 2:
        raise ValueError("Invalid window")
    streams = []
    buffers = []
    sets = []
    for n, edges in pair:
        if not (0 < n < 2**31 and edges) or any(
            not (0 <= h < n and 0 <= t < n and 0 <= r < 2**31) for h, r, t in edges
        ):
            raise ValueError("Invalid graph")
        streams.append(SplitStream(seed, domain, list(range(n))))
        buffers.append(np.empty((width, len(edges), 5), np.int32))
        sets.append(set(edges))
    common = streams[0]
    orders: list[Any] = [None, None]
    sizes = [len(edges) for _, edges in pair]
    for i in range(epochs * max(sizes)):
        head = common.side.random() < 0.5
        common.draw.seed(common.proposals.getrandbits(128))
        words: list[int] = []
        for arm, (n, edges) in enumerate(pair):
            epoch, j = divmod(i, sizes[arm])
            if epoch >= epochs:
                continue
            if j == 0:
                orders[arm] = edges.copy()
                streams[arm].shuffle(orders[arm])
            edge = orders[arm][j]
            c = _pick(edge, head, n, sets[arm], words, common.draw)
            index = epoch % width
            buffers[arm][index, j] = (*edge, head, c)
            if j + 1 == sizes[arm] and (index + 1 == width or epoch + 1 == epochs):
                yield arm, buffers[arm][: index + 1]
                buffers[arm] = np.empty_like(buffers[arm])
