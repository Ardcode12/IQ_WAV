"""
De-interleavers: block, convolutional, diagonal, pseudo-random.
All operate on flat NumPy int8 bit arrays and return de-interleaved bit arrays.
"""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np


@dataclass
class DeinterleaveResult:
    scheme: str
    output_bits: np.ndarray
    input_length: int
    output_length: int
    params: dict


def deinterleave(
    bits: np.ndarray,
    scheme: str,
    rows: int = 8,
    cols: int = 8,
    depth: int = 5,
    period: int = None,
    seed: int = 42,
    length: int = None,
    progress_cb=None,
) -> DeinterleaveResult:
    """
    Top-level de-interleaver dispatcher.
    scheme: block | convolutional | diagonal | pseudo_random
    """
    def _cb(p, m):
        if progress_cb: progress_cb(p, m)

    _cb(10, f"De-interleaving ({scheme})…")
    bits = np.asarray(bits, dtype=np.int8)
    # None-safe defaults (API payloads may send explicit nulls)
    rows = rows or 8
    cols = cols or 8
    depth = depth or 5
    seed = 42 if seed is None else seed
    period = period or depth

    if scheme == "block":
        out = _block_deinterleave(bits, rows, cols)
        params = {"rows": rows, "cols": cols}
    elif scheme == "convolutional":
        out = _convolutional_deinterleave(bits, depth)
        params = {"depth": depth}
    elif scheme == "diagonal":
        out = _diagonal_deinterleave(bits, depth, period or depth)
        params = {"depth": depth, "period": period or depth}
    elif scheme == "pseudo_random":
        n = length or len(bits)
        out = _pseudo_random_deinterleave(bits, seed, n)
        params = {"seed": seed, "length": n}
    else:
        raise ValueError(f"Unknown de-interleaving scheme: {scheme}")

    _cb(100, "De-interleaving complete")
    return DeinterleaveResult(
        scheme=scheme,
        output_bits=out,
        input_length=len(bits),
        output_length=len(out),
        params=params,
    )


# ─────────────────────────────────────────────────────────────────────────────
# Block de-interleaver
# ─────────────────────────────────────────────────────────────────────────────

def _block_deinterleave(bits: np.ndarray, rows: int, cols: int) -> np.ndarray:
    """
    Block (rectangular) de-interleaver.
    Written column-by-column (interleaver writes row-by-row, reads col-by-col).
    """
    n = rows * cols
    # Pad if necessary
    pad = (n - len(bits) % n) % n
    padded = np.concatenate([bits, np.zeros(pad, dtype=np.int8)])
    n_blocks = len(padded) // n
    out_blocks = []
    for b in range(n_blocks):
        block = padded[b * n: (b + 1) * n].reshape(rows, cols)
        # De-interleave: read row-by-row from transposed (column-written) matrix
        out_blocks.append(block.T.flatten())
    return np.concatenate(out_blocks)[:len(bits)]


# ─────────────────────────────────────────────────────────────────────────────
# Convolutional (Ramsey) de-interleaver
# ─────────────────────────────────────────────────────────────────────────────

def _convolutional_deinterleave(bits: np.ndarray, depth: int) -> np.ndarray:
    """
    Convolutional de-interleaver (shift-register based).
    depth: number of shift register stages.
    """
    N = depth
    B = N  # block size = N
    # Shift registers: register i has length (N-1-i)
    regs = [np.zeros(max(0, i), dtype=np.int8) for i in range(N)]
    out = []

    for idx in range(0, len(bits) - len(bits) % N, N):
        block = bits[idx: idx + N]
        out_block = np.zeros(N, dtype=np.int8)
        for i in range(N):
            delay = N - 1 - i
            if delay == 0:
                out_block[i] = block[i]
            elif len(regs[i]) >= delay:
                out_block[i] = regs[i][0]
                regs[i] = np.roll(regs[i], -1)
                regs[i][-1] = block[i]
            else:
                out_block[i] = block[i]
        out.append(out_block)

    return np.concatenate(out) if out else bits.copy()


# ─────────────────────────────────────────────────────────────────────────────
# Diagonal de-interleaver
# ─────────────────────────────────────────────────────────────────────────────

def _diagonal_deinterleave(bits: np.ndarray, depth: int, period: int) -> np.ndarray:
    """
    Diagonal de-interleaver. Common in DVB and satellite comms.
    """
    n = len(bits)
    out = np.zeros(n, dtype=np.int8)
    # Build permutation: bit i goes to position (i + (i//period)*depth) % n
    for i in range(n):
        src = (i - (i // period) * depth) % n
        out[i] = bits[src]
    return out


# ─────────────────────────────────────────────────────────────────────────────
# Pseudo-random de-interleaver
# ─────────────────────────────────────────────────────────────────────────────

def _pseudo_random_deinterleave(bits: np.ndarray, seed: int, length: int) -> np.ndarray:
    """
    Pseudo-random de-interleaver using a seeded RNG permutation.
    """
    rng = np.random.RandomState(seed)
    n = min(len(bits), length)
    perm = rng.permutation(n)
    # Inverse permutation
    inv_perm = np.empty_like(perm)
    inv_perm[perm] = np.arange(n)
    return bits[:n][inv_perm]
