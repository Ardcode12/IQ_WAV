"""
Interleavers — exact inverses of the de-interleavers in `deinterleavers.py`.

Used by the test-signal generator and by round-trip validation of candidate
identification. Each `*_interleave` maps original bits -> transmitted bits so
that `deinterleave(interleave(bits))[:len(bits)] == bits`.
"""
from __future__ import annotations

import numpy as np

_SUPPORTED = ("block", "convolutional", "diagonal", "pseudo_random")


def block_interleave(bits: np.ndarray, rows: int = 8, cols: int = 8) -> np.ndarray:
    bits = np.asarray(bits, dtype=np.int8)
    n = rows * cols
    pad = (n - len(bits) % n) % n
    padded = np.concatenate([bits, np.zeros(pad, dtype=np.int8)])
    out = []
    for b in range(len(padded) // n):
        block = padded[b * n:(b + 1) * n].reshape(cols, rows)
        out.append(block.T.flatten())
    return np.concatenate(out) if out else bits.copy()


def diagonal_interleave(bits: np.ndarray, depth: int = 5, period: int | None = None) -> np.ndarray:
    bits = np.asarray(bits, dtype=np.int8)
    n = len(bits)
    period = period or depth
    # De-interleaver reads src(i) = (i - (i // period) * depth) % n
    src = np.array([(i - (i // period) * depth) % n for i in range(n)], dtype=int)
    out = np.zeros(n, dtype=np.int8)
    out[src] = bits
    return out


def pseudo_random_interleave(bits: np.ndarray, seed: int = 42, length: int | None = None) -> np.ndarray:
    bits = np.asarray(bits, dtype=np.int8)
    n = min(len(bits), length) if length else len(bits)
    rng = np.random.RandomState(seed)
    perm = rng.permutation(n)
    inv_perm = np.empty_like(perm)
    inv_perm[perm] = np.arange(n)
    out = np.zeros(n, dtype=np.int8)
    out[inv_perm] = bits[:n]
    return out


def _conv_deinterleave_indices(n: int, depth: int) -> list[int]:
    """Replicate `_convolutional_deinterleave` position mapping using Python ints."""
    N = depth
    regs: list[list[int]] = [[] for _ in range(N)]
    out: list[int] = []
    limit = n - n % N
    for idx in range(0, limit, N):
        block = list(range(idx, idx + N))
        out_block = [0] * N
        for i in range(N):
            delay = N - 1 - i
            if delay == 0:
                out_block[i] = block[i]
            elif len(regs[i]) >= delay:
                out_block[i] = regs[i][0]
                regs[i] = regs[i][1:] + [block[i]]
            else:
                out_block[i] = block[i]
        out.extend(out_block)
    return out


def convolutional_interleave(bits: np.ndarray, depth: int = 5) -> np.ndarray:
    bits = np.asarray(bits, dtype=np.int8)
    n = len(bits)
    if n % depth != 0:
        raise ValueError(f"convolutional interleaving requires len(bits) % depth == 0 (got {n} % {depth})")
    src = _conv_deinterleave_indices(n, depth)
    out = np.zeros(n, dtype=np.int8)
    out[src] = bits
    return out


def interleave(bits: np.ndarray, scheme: str, **params) -> np.ndarray:
    if scheme == "block":
        return block_interleave(bits, params.get("rows", 8), params.get("cols", 8))
    if scheme == "convolutional":
        return convolutional_interleave(bits, params.get("depth", 5))
    if scheme == "diagonal":
        return diagonal_interleave(bits, params.get("depth", 5), params.get("period"))
    if scheme == "pseudo_random":
        return pseudo_random_interleave(bits, params.get("seed", 42), params.get("length"))
    raise ValueError(f"Unknown interleaving scheme: {scheme}")
