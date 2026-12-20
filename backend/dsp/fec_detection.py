"""
FEC identification by candidate testing.

Convolutional codes are detected with a fast GF(2) parity-check syndrome:
a valid rate-1/2 codeword satisfies  g2(D)·c1(D) ⊕ g1(D)·c2(D) = 0.
That is O(N·K) and needs no Viterbi pass, so we can test many candidates.
The winner is then decoded properly (once) to recover the payload.

Reed-Solomon is tested with the existing decoder + a text-validity score.
"""
from __future__ import annotations

import numpy as np

from .fec import fec_decode
from .text_analysis import text_score

CONV_CODES = [
    {
        "constraint_length": 7,
        "polynomials": [0o171, 0o133],
        "rate": "1/2",
        "desc": "convolutional rate-1/2 K=7 [171,133]",
    },
    {
        "constraint_length": 3,
        "polynomials": [0o5, 0o7],
        "rate": "1/2",
        "desc": "convolutional rate-1/2 K=3 [5,7]",
    },
]

RS_N, RS_K = 255, 223


def _pol2bits(poly: int) -> np.ndarray:
    """Polynomial -> coefficient bits, LSB first (matches commpy's ordering)."""
    return np.array([int(c) for c in bin(poly)[2:][::-1]], dtype=np.int64)


def conv_syndrome_ratio(bits: np.ndarray, polynomials: list[int]) -> float:
    """Fraction of non-zero parity checks; ~0 for a valid codeword, ~0.5 otherwise."""
    bits = np.asarray(bits, dtype=np.int8)
    c1 = bits[0::2].astype(np.int64)
    c2 = bits[1::2].astype(np.int64)
    if len(c1) < 2 or len(c2) < 2:
        return 1.0

    g1, g2 = polynomials[0], polynomials[1]
    a = np.convolve(c1, _pol2bits(g2)) & 1
    b = np.convolve(c2, _pol2bits(g1)) & 1
    m = min(len(a), len(b))
    if m == 0:
        return 1.0
    return float(np.mean(a[:m] ^ b[:m]))


def evaluate(bits: np.ndarray) -> list[dict]:
    """
    Score every FEC candidate against a bitstream.

    Returns a list of candidate dicts with `scheme`, `params`, `score` in [0, 1].
    """
    bits = np.asarray(bits, dtype=np.int8)
    out: list[dict] = []

    # ── No FEC ──
    out.append({
        "scheme": "none",
        "label": "none",
        "params": {},
        "score": text_score(bits),
        "method": "text",
    })

    # ── Convolutional (fast syndrome) ──
    for code in CONV_CODES:
        syn = conv_syndrome_ratio(bits, code["polynomials"])
        out.append({
            "scheme": "convolutional",
            "label": "convolutional",
            "params": {
                "constraint_length": code["constraint_length"],
                "polynomials": code["polynomials"],
                "rate": code["rate"],
            },
            "score": float(max(0.0, min(1.0, 1.0 - 2.0 * syn))),
            "syndrome": syn,
            "desc": code["desc"],
            "method": "syndrome",
        })

    # ── Reed-Solomon ──
    try:
        res = fec_decode(bits, "reed_solomon", rs_n=RS_N, rs_k=RS_K)
        rs_score = text_score(res.decoded_bits) if res.decode_success else 0.0
    except Exception:
        rs_score = 0.0
    out.append({
        "scheme": "reed_solomon",
        "label": "reed_solomon",
        "params": {"rs_n": RS_N, "rs_k": RS_K, "rate": "~0.87"},
        "score": float(rs_score),
        "method": "decode",
    })

    return out


def decode(bits: np.ndarray, scheme: str, params: dict) -> np.ndarray:
    """Decode bits with the chosen FEC candidate, returning message bits."""
    bits = np.asarray(bits, dtype=np.int8)
    if scheme == "none":
        return bits
    if scheme == "convolutional":
        res = fec_decode(
            bits, "viterbi",
            constraint_length=params.get("constraint_length", 7),
            polynomials=params.get("polynomials"),
        )
        return res.decoded_bits
    if scheme == "reed_solomon":
        res = fec_decode(bits, "reed_solomon",
                         rs_n=params.get("rs_n", RS_N), rs_k=params.get("rs_k", RS_K))
        return res.decoded_bits
    return bits
