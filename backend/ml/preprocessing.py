"""
V3 preprocessing — must match the training pipeline exactly.

Training flow (see the model training script):
    X (N, 2, 128)  [I, Q]
    -> rms_normalize over axes (1, 2)
    -> I, Q, magnitude, phase difference
    -> features (N, 4, 128)

For production the same transform is applied per 128-sample window extracted
from a (possibly long) complex IQ stream. No augmentation is applied.
"""
from __future__ import annotations

import numpy as np

WINDOW = 128
HOP = 64


def rms_normalize(x: np.ndarray) -> np.ndarray:
    """RMS-normalize (N, 2, L) samples over the last two axes."""
    rms = np.sqrt(np.mean(x ** 2, axis=(1, 2), keepdims=True))
    rms = np.maximum(rms, 1e-8)
    return x / rms


def create_v3_features(x: np.ndarray) -> np.ndarray:
    """
    Build the 4-channel V3 features from (N, 2, L) I/Q samples.

    Returns (N, 4, L): I, Q, magnitude, phase difference.
    """
    x = np.asarray(x, dtype=np.float32)
    if x.ndim != 3 or x.shape[1] != 2:
        raise ValueError(f"expected (N, 2, L) input, got {x.shape}")

    # RMS normalization (identical to training)
    x = rms_normalize(x)

    i = x[:, 0, :]
    q = x[:, 1, :]

    magnitude = np.sqrt(i ** 2 + q ** 2 + 1e-8)

    phase = np.arctan2(q, i)
    phase_unwrapped = np.unwrap(phase, axis=1)
    phase_diff = np.diff(phase_unwrapped, axis=1)

    # Keep length = L by prepending a single zero (as in training)
    phase_diff = np.pad(phase_diff, ((0, 0), (1, 0)), mode="constant")

    features = np.stack([i, q, magnitude, phase_diff], axis=1)
    return features.astype(np.float32)


def sliding_windows(
    iq: np.ndarray,
    window: int = WINDOW,
    hop: int = HOP,
) -> np.ndarray:
    """
    Split a complex IQ stream into (N, 2, window) I/Q windows.

    Signals shorter than one window are zero-padded to a single window.
    The final partial window is included by starting it at the signal end.
    """
    iq = np.asarray(iq, dtype=np.complex64)
    n = len(iq)
    if n == 0:
        return np.empty((0, 2, window), dtype=np.float32)

    if n < window:
        padded = np.zeros(window, dtype=np.complex64)
        padded[:n] = iq
        iq, n = padded, window

    starts = list(range(0, n - window + 1, hop))
    if starts[-1] != n - window:
        starts.append(n - window)

    wins = np.stack([iq[s:s + window] for s in starts])          # (N, window)
    return np.stack([wins.real, wins.imag], axis=1).astype(np.float32)  # (N, 2, window)
