"""
Joint FEC + interleaving identification.

Transmitter chain (reversed at the receiver):
    payload -> FEC encode -> interleave -> modulate
    demod -> de-interleave (candidate) -> FEC decode (candidate) -> payload

Because interleaving alone is unscoreable on random-looking data, we jointly
search interleave candidates × FEC candidates and keep the pair that yields the
most plausible result (valid codeword / text-like payload).
"""
from __future__ import annotations

import numpy as np

from .fec_detection import evaluate, decode
from .interleave_detection import default_candidates, apply_candidate
from .text_analysis import text_score, recovered_text, to_bytes

FOUND_THRESHOLD = 0.65        # candidate score to make a confident claim
PAYLOAD_TEXT_THRESHOLD = 0.60  # decoded payload must look like text

_PERIODS = (2, 3, 4, 5, 6, 8, 10, 16, 20, 32, 40, 64)


def _degenerate(bits: np.ndarray) -> bool:
    """
    Reject candidates whose de-interleaved output is degenerate/periodic.

    Non-bijective de-interleavers (e.g. diagonal with depth == period) collapse
    the stream into a repeating pattern that can look like valid text or a valid
    codeword, causing false positives.
    """
    bits = np.asarray(bits)
    if bits.size < 64:
        return True

    ones = float(bits.mean())
    if ones < 0.05 or ones > 0.95:
        return True

    for p in _PERIODS:
        if bits.size >= 4 * p:
            rows = bits[:bits.size - bits.size % p].reshape(-1, p)
            if np.all(rows == rows[0]):
                return True

    data = to_bytes(bits)
    if len(data) >= 4 and len(set(data)) <= 2:
        return True

    return False


def _empty(reason: str) -> dict:
    return {
        "found": False,
        "reason": reason,
        "fec": {"type": "unknown", "confidence": 0.0, "params": {}, "desc": ""},
        "interleaving": {"type": "unknown", "confidence": 0.0, "params": {}},
        "payload": {"found": False, "text": "", "score": 0.0, "bit_count": 0},
        "candidates": [],
    }


def identify_fec_and_interleaving(
    demod_bits: np.ndarray,
    search_bits: int = 16384,
    max_interleave_candidates: int = 64,
    final_decode_bits: int = 8192,
) -> dict:
    bits = np.asarray(demod_bits, dtype=np.int8).reshape(-1)
    if bits.size < 32:
        return _empty("signal too short for identification")

    probe = bits[:search_bits]

    best = None
    ranked: list[dict] = []
    for ic in default_candidates(max_interleave_candidates):
        di = apply_candidate(probe, ic)
        if di.size < 32 or _degenerate(di):
            continue
        for s in evaluate(di):
            combined = float(s["score"] - ic.prior)
            entry = {"interleaving": ic, "fec": s, "combined": combined}
            ranked.append(entry)
            if best is None or combined > best["combined"]:
                best = entry

    if best is None:
        return _empty("no viable candidates")

    ic = best["interleaving"]
    fec = best["fec"]

    # Decode the full stream once with the winning pair to recover the payload
    full = apply_candidate(bits[:final_decode_bits], ic)
    decoded = decode(full, fec["scheme"], fec["params"])
    payload_score = text_score(decoded)
    text = recovered_text(decoded)

    identified = best["combined"] >= FOUND_THRESHOLD
    found_payload = payload_score >= PAYLOAD_TEXT_THRESHOLD and bool(text.strip())

    # Interleaving confidence = winner score blended with its margin over other schemes
    def scheme_best(scheme: str) -> float:
        vals = [r["combined"] for r in ranked if r["interleaving"].scheme == scheme]
        return max(vals) if vals else -1.0

    others = [scheme_best(s) for s in
              ("none", "block", "convolutional", "diagonal", "pseudo_random")
              if s != ic.scheme]
    margin = best["combined"] - max(others) if others else best["combined"]
    il_conf = float(max(0.0, min(1.0, (best["combined"] + max(margin, 0.0)) / 2)))

    top = sorted(ranked, key=lambda r: r["combined"], reverse=True)[:6]
    candidates = [{
        "interleaving": r["interleaving"].label,
        "interleaving_params": r["interleaving"].params(),
        "fec": r["fec"]["label"],
        "fec_params": r["fec"]["params"],
        "score": round(r["combined"], 4),
    } for r in top]

    return {
        "found": identified,
        "fec": {
            "type": fec["label"] if identified else "unknown",
            "confidence": round(float(fec["score"]), 4),
            "params": fec["params"],
            "desc": fec.get("desc", ""),
        },
        "interleaving": {
            "type": ic.scheme if identified else "unknown",
            "confidence": round(il_conf, 4),
            "params": ic.params(),
        },
        "payload": {
            "found": found_payload,
            "text": text,
            "score": round(float(payload_score), 4),
            "bit_count": int(len(decoded)),
        },
        "candidates": candidates,
    }
