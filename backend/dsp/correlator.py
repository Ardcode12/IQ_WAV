"""
Bitstream correlator: cross-correlate decoded bits against sync word candidates.
Uses sliding XOR popcount for speed.
"""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np


@dataclass
class CorrelationPeak:
    position: int
    sync_word_name: str
    pattern: str
    confidence: float
    hamming_distance: int


@dataclass
class CorrelationResult:
    peaks: list[CorrelationPeak]
    annotated_segments: list[dict]  # [{start, end, type: 'header'|'payload'|'unknown'}]
    total_bits: int


def correlate_sync_words(
    bits: np.ndarray,
    sync_words: list[dict],  # [{"name": str, "bit_pattern": str}]
    threshold: float = 0.8,
    progress_cb=None,
) -> CorrelationResult:
    """
    Correlate bits against all provided sync word patterns.
    sync_words: list of {"name": str, "bit_pattern": "10101010..."}
    threshold: minimum normalised correlation [0, 1] to report a hit.
    """
    def _cb(p, m):
        if progress_cb: progress_cb(p, m)

    bits = np.asarray(bits, dtype=np.int8)
    if threshold is None:
        threshold = 0.8
    all_peaks: list[CorrelationPeak] = []

    _cb(5, "Starting sync word correlation…")

    for sw_idx, sw in enumerate(sync_words):
        pct = 5 + int(80 * sw_idx / max(len(sync_words), 1))
        _cb(pct, f"Correlating: {sw['name']}…")

        pattern = np.array([int(b) for b in sw["bit_pattern"] if b in "01"], dtype=np.int8)
        if len(pattern) == 0:
            continue

        peaks = _sliding_correlation(bits, pattern, threshold)
        for pos, conf, hdist in peaks:
            all_peaks.append(CorrelationPeak(
                position=pos,
                sync_word_name=sw["name"],
                pattern=sw["bit_pattern"],
                confidence=conf,
                hamming_distance=hdist,
            ))

    _cb(90, "Building segment annotations…")
    all_peaks.sort(key=lambda p: p.position)
    segments = _build_segments(all_peaks, len(bits))

    _cb(100, "Correlation complete")
    return CorrelationResult(
        peaks=all_peaks,
        annotated_segments=segments,
        total_bits=len(bits),
    )


def _sliding_correlation(
    bits: np.ndarray,
    pattern: np.ndarray,
    threshold: float,
) -> list[tuple[int, float, int]]:
    """
    Slide pattern over bits, compute normalised Hamming similarity at each position.
    Returns list of (position, confidence, hamming_distance).
    """
    n = len(bits)
    m = len(pattern)
    if m > n:
        return []

    results = []
    # Vectorised sliding window using stride tricks
    # Build a 2D view: shape (n-m+1, m)
    shape = (n - m + 1, m)
    strides = (bits.strides[0], bits.strides[0])
    windows = np.lib.stride_tricks.as_strided(bits, shape=shape, strides=strides)

    # XOR with pattern → count mismatches (Hamming distance)
    xor = windows ^ pattern[np.newaxis, :]
    hamming = xor.sum(axis=1)
    conf = 1.0 - hamming / m

    # Find positions above threshold
    hit_positions = np.where(conf >= threshold)[0]
    for pos in hit_positions:
        results.append((int(pos), float(conf[pos]), int(hamming[pos])))

    return results


def _build_segments(peaks: list[CorrelationPeak], total_bits: int) -> list[dict]:
    """
    Annotate bitstream into header / payload / unknown segments
    based on correlation peak positions.
    """
    if not peaks:
        return [{"start": 0, "end": total_bits, "type": "unknown"}]

    segments = []
    prev_end = 0

    for i, peak in enumerate(peaks):
        sw_len = len(peak.pattern)
        next_pos = peaks[i + 1].position if i + 1 < len(peaks) else total_bits

        # Unknown region before sync word
        if peak.position > prev_end:
            segments.append({"start": prev_end, "end": peak.position, "type": "unknown"})

        # Header (sync word)
        segments.append({
            "start": peak.position,
            "end": peak.position + sw_len,
            "type": "header",
            "sync_word": peak.sync_word_name,
            "confidence": round(peak.confidence, 3),
        })

        # Payload between this sync word and the next
        payload_start = peak.position + sw_len
        if payload_start < next_pos:
            segments.append({"start": payload_start, "end": next_pos, "type": "payload"})

        prev_end = next_pos

    return segments
