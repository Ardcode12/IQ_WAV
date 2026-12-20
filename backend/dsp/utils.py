"""
DSP utility functions: resampling, windowing, power calculations.
"""
from __future__ import annotations

import numpy as np
from scipy import signal as sp_signal


def resample_to_rate(iq: np.ndarray, src_rate: float, dst_rate: float) -> np.ndarray:
    """Resample an IQ array from src_rate to dst_rate."""
    if abs(src_rate - dst_rate) < 1.0:
        return iq
    from math import gcd
    ratio_num = int(dst_rate)
    ratio_den = int(src_rate)
    g = gcd(ratio_num, ratio_den)
    return sp_signal.resample_poly(iq, ratio_num // g, ratio_den // g).astype(np.complex64)


def apply_window(iq: np.ndarray, window: str = "hann") -> np.ndarray:
    """Apply a window function to an IQ block."""
    win = sp_signal.get_window(window, len(iq))
    return iq * win.astype(np.float32)


def normalize_power(iq: np.ndarray, target_rms: float = 1.0) -> np.ndarray:
    """Normalize IQ array to target RMS power."""
    rms = np.sqrt(np.mean(np.abs(iq) ** 2))
    if rms < 1e-12:
        return iq
    return iq * (target_rms / rms)


def db_to_linear(db: float) -> float:
    return 10 ** (db / 20)


def linear_to_db(linear: float) -> float:
    return 20 * np.log10(max(linear, 1e-20))


def power_db(iq: np.ndarray) -> float:
    """RMS power in dBm."""
    rms = np.sqrt(np.mean(np.abs(iq) ** 2))
    return 20 * np.log10(max(rms, 1e-20)) + 30


def bits_to_bytes(bits: np.ndarray) -> bytes:
    """Pack a binary bit array (int8) into bytes."""
    pad = (8 - len(bits) % 8) % 8
    padded = np.concatenate([bits, np.zeros(pad, dtype=np.int8)])
    return np.packbits(padded.astype(np.uint8)).tobytes()


def bytes_to_bits(data: bytes) -> np.ndarray:
    """Unpack bytes into a binary bit array."""
    return np.unpackbits(np.frombuffer(data, dtype=np.uint8)).astype(np.int8)
