"""
Bitstream text analysis helpers used for FEC / interleaving candidate scoring.

A correctly de-interleaved + FEC-decoded payload should look like text
(printable ASCII / valid UTF-8), whereas a wrong guess yields pseudo-random
bytes. These metrics turn that intuition into a score.
"""
from __future__ import annotations

import numpy as np

from .utils import bits_to_bytes

# ASCII printable range plus common whitespace controls
_PRINTABLE = set(range(0x20, 0x7F)) | {0x09, 0x0A, 0x0B, 0x0C, 0x0D}


def to_bytes(bits: np.ndarray) -> bytes:
    """Pack a bit array (int8) into bytes, left-aligned."""
    bits = np.asarray(bits, dtype=np.int8)
    if bits.size == 0:
        return b""
    return bits_to_bytes(bits)


def printable_ratio(data: bytes) -> float:
    if not data:
        return 0.0
    good = sum(1 for b in data if b in _PRINTABLE)
    return good / len(data)


def is_valid_utf8(data: bytes) -> bool:
    try:
        data.decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False


def text_score(bits: np.ndarray, min_bytes: int = 4) -> float:
    """
    Score in [0, 1] describing how text-like a decoded bitstream is.

    Random bytes score ~0.37 (printable ratio of all 256 values);
    genuine ASCII text scores close to 1.0.
    """
    data = to_bytes(bits)
    # Drop trailing null padding introduced by block interleaving / FEC tails
    data = data.rstrip(b"\x00")
    if len(data) < min_bytes:
        return 0.0

    pr = printable_ratio(data)
    score = pr

    if is_valid_utf8(data):
        score += 0.10

    # Penalise degenerate / low-diversity streams (e.g. collapsed interleavers
    # producing 's$s$s$...' or all-zero payloads)
    unique = len(set(data))
    if unique <= 1:
        score *= 0.15
    elif unique <= 3:
        score *= 0.20
    elif unique <= 6:
        score *= 0.50

    return float(min(score, 1.0))


def extract_printable_strings(data: bytes, min_len: int = 3) -> list[str]:
    """Extract runs of printable characters, like the Unix `strings` tool."""
    out: list[str] = []
    current: list[str] = []
    for b in data:
        if b in _PRINTABLE and b not in (0x09, 0x0A, 0x0B, 0x0C, 0x0D):
            current.append(chr(b))
        else:
            if len(current) >= min_len:
                out.append("".join(current))
            current = []
    if len(current) >= min_len:
        out.append("".join(current))
    return out


def recovered_text(bits: np.ndarray, min_len: int = 3) -> str:
    """Best-effort human-readable payload from a decoded bitstream."""
    data = to_bytes(bits)
    strings = extract_printable_strings(data, min_len=min_len)
    return " ".join(strings)
