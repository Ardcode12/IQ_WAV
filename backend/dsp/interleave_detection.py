"""
Interleaving identification by candidate generation + de-interleaving.

We don't try to score an interleaver on its own (random data stays random);
instead the joint orchestrator in `signal_id.py` de-interleaves with each
candidate and scores the resulting FEC candidate.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .deinterleavers import deinterleave


@dataclass
class InterleaveCandidate:
    scheme: str                       # none | block | convolutional | diagonal | pseudo_random
    label: str
    rows: int = 8
    cols: int = 8
    depth: int = 5
    period: int | None = None
    seed: int = 42
    prior: float = 0.0                # small prefer-simple penalty

    def params(self) -> dict:
        if self.scheme == "block":
            return {"rows": self.rows, "cols": self.cols}
        if self.scheme == "convolutional":
            return {"depth": self.depth}
        if self.scheme == "diagonal":
            return {"depth": self.depth, "period": self.period or self.depth}
        if self.scheme == "pseudo_random":
            return {"seed": self.seed}
        return {}


# Curated block dimensions (kept small so the search stays bounded)
_BLOCK_DIMS = [(4, 4), (8, 8), (16, 16), (32, 32), (2, 8), (8, 2),
               (4, 8), (8, 4), (16, 8), (8, 16), (2, 4), (4, 2),
               (3, 4), (4, 3), (5, 5), (10, 10)]
_CONV_DEPTHS = [2, 3, 4, 5, 6, 8, 10, 12, 16]
_DIAG = [(5, 5), (8, 8), (16, 16), (10, 5)]
_PR_SEEDS = list(range(0, 16))


def default_candidates(max_candidates: int = 64) -> list[InterleaveCandidate]:
    out: list[InterleaveCandidate] = [
        InterleaveCandidate("none", "none", prior=0.0),
    ]
    for r, c in _BLOCK_DIMS:
        out.append(InterleaveCandidate("block", f"block {r}x{c}", rows=r, cols=c, prior=0.02))
    for d in _CONV_DEPTHS:
        out.append(InterleaveCandidate("convolutional", f"conv depth {d}", depth=d, prior=0.03))
    for d, p in _DIAG:
        out.append(InterleaveCandidate("diagonal", f"diagonal {d}/{p}", depth=d, period=p, prior=0.03))
    for s in _PR_SEEDS:
        out.append(InterleaveCandidate("pseudo_random", f"pseudo-random seed {s}", seed=s, prior=0.03))
    return out[:max_candidates]


def apply_candidate(bits: np.ndarray, candidate: InterleaveCandidate) -> np.ndarray:
    bits = np.asarray(bits, dtype=np.int8)
    if candidate.scheme == "none":
        return bits
    result = deinterleave(
        bits,
        candidate.scheme,
        rows=candidate.rows,
        cols=candidate.cols,
        depth=candidate.depth,
        period=candidate.period,
        seed=candidate.seed,
        length=len(bits),
    )
    return result.output_bits
