"""
Parameter estimation: PSD, spectrogram, SNR, modulation classification.
All functions take NumPy arrays and return plain Python dicts.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Optional

import numpy as np
from scipy import signal as sp_signal
from scipy.fft import fft, fftshift, fftfreq


# ─────────────────────────────────────────────────────────────────────────────
# Public result types
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class ModulationCandidate:
    name: str
    confidence: float


@dataclass
class EstimationResult:
    sample_rate: float
    snr_db: float
    center_freq_offset: float   # Hz offset from nominal center
    signal_bandwidth: float     # 3 dB bandwidth in Hz
    symbol_rate: float          # Estimated baud rate
    modulation_type: str
    modulation_confidence: float
    modulation_candidates: list[ModulationCandidate]
    fec_type: str
    fec_confidence: float
    interleaving_type: str
    interleaving_confidence: float
    psd_freqs: list[float]       # Downsampled for API response
    psd_powers: list[float]      # dBm
    spectrogram_times: list[float]
    spectrogram_freqs: list[float]
    spectrogram_matrix: list[list[float]]  # dBm, shape [n_times][n_freqs]


# ─────────────────────────────────────────────────────────────────────────────
# Top-level entry point
# ─────────────────────────────────────────────────────────────────────────────

def estimate_parameters(
    iq: np.ndarray,
    sample_rate: float,
    progress_cb=None,
) -> EstimationResult:
    """
    Full parameter estimation pipeline on an IQ array.
    progress_cb(pct: int, msg: str) is called at each stage.
    """
    def _cb(pct, msg):
        if progress_cb:
            progress_cb(pct, msg)

    iq = np.asarray(iq)
    if iq.size == 0:
        raise ValueError("Signal is empty — nothing to analyze.")

    _cb(5, "Computing PSD…")
    freqs, psd_db = compute_psd(iq, sample_rate)

    _cb(20, "Computing spectrogram…")
    spec_t, spec_f, spec_matrix = compute_spectrogram(iq, sample_rate)

    _cb(35, "Estimating SNR…")
    snr_db = _estimate_snr(psd_db)

    _cb(45, "Estimating bandwidth…")
    bw = _estimate_bandwidth(freqs, psd_db)
    offset = _estimate_center_offset(freqs, psd_db)

    _cb(55, "Estimating symbol rate…")
    sym_rate = _estimate_symbol_rate(iq, sample_rate)

    _cb(65, "Classifying modulation…")
    mod_type, mod_conf, candidates = _classify_modulation(iq, sample_rate, sym_rate)

    _cb(80, "Estimating FEC / interleaving…")
    fec_type, fec_conf = _estimate_fec(iq, sample_rate)
    il_type, il_conf = _estimate_interleaving()

    _cb(95, "Downsampling for display…")
    display_n = 1024
    ds_freqs, ds_psd = _downsample_psd(freqs, psd_db, display_n)
    spec_matrix_ds = _downsample_spectrogram(spec_matrix, max_time_bins=128, max_freq_bins=256)

    _cb(100, "Complete")

    return EstimationResult(
        sample_rate=sample_rate,
        snr_db=float(snr_db),
        center_freq_offset=float(offset),
        signal_bandwidth=float(bw),
        symbol_rate=float(sym_rate),
        modulation_type=mod_type,
        modulation_confidence=float(mod_conf),
        modulation_candidates=[{"name": c.name, "confidence": round(c.confidence, 3)} for c in candidates],
        fec_type=fec_type,
        fec_confidence=float(fec_conf),
        interleaving_type=il_type,
        interleaving_confidence=float(il_conf),
        psd_freqs=ds_freqs.tolist(),
        psd_powers=ds_psd.tolist(),
        spectrogram_times=spec_t[::max(1, len(spec_t)//128)].tolist(),
        spectrogram_freqs=spec_f[::max(1, len(spec_f)//256)].tolist(),
        spectrogram_matrix=spec_matrix_ds,
    )


# ─────────────────────────────────────────────────────────────────────────────
# PSD (Welch's method)
# ─────────────────────────────────────────────────────────────────────────────

def compute_psd(
    iq: np.ndarray,
    sample_rate: float,
    nperseg: int = 1024,
    noverlap: int = 512,
) -> tuple[np.ndarray, np.ndarray]:
    """Return (frequencies Hz, power dBm) arrays."""
    n = len(iq)
    # Keep nperseg/noverlap consistent for short signals (noverlap < nperseg)
    nperseg = max(1, min(nperseg, n))
    noverlap = max(0, min(noverlap, nperseg - 1))
    freqs, psd = sp_signal.welch(
        iq,
        fs=sample_rate,
        nperseg=nperseg,
        noverlap=noverlap,
        return_onesided=False,
        scaling="density",
    )
    freqs = fftshift(freqs)
    psd = fftshift(psd)
    psd_db = 10 * np.log10(np.maximum(np.abs(psd), 1e-20)) + 30  # dBm
    return freqs, psd_db


# ─────────────────────────────────────────────────────────────────────────────
# Spectrogram (STFT)
# ─────────────────────────────────────────────────────────────────────────────

def compute_spectrogram(
    iq: np.ndarray,
    sample_rate: float,
    nperseg: int = 256,
    noverlap: int = 192,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (times, frequencies, power_matrix_dBm)."""
    n = len(iq)
    # Keep nperseg/noverlap consistent for short signals (noverlap < nperseg)
    nperseg = max(1, min(nperseg, n))
    noverlap = max(0, min(noverlap, nperseg - 1))
    f, t, Zxx = sp_signal.stft(
        iq,
        fs=sample_rate,
        nperseg=nperseg,
        noverlap=noverlap,
        return_onesided=False,
    )
    # Shift frequencies to center
    f = fftshift(f)
    Zxx = fftshift(Zxx, axes=0)
    power_db = 10 * np.log10(np.maximum(np.abs(Zxx) ** 2, 1e-20)) + 30
    return t, f, power_db


# ─────────────────────────────────────────────────────────────────────────────
# Internal estimation helpers
# ─────────────────────────────────────────────────────────────────────────────

def _estimate_snr(psd_db: np.ndarray) -> float:
    """Estimate SNR by comparing peak power to noise floor."""
    noise_floor = np.percentile(psd_db, 20)
    signal_peak = np.percentile(psd_db, 95)
    return float(signal_peak - noise_floor)


def _estimate_bandwidth(freqs: np.ndarray, psd_db: np.ndarray) -> float:
    """Estimate 3 dB occupied bandwidth."""
    peak = psd_db.max()
    threshold = peak - 3.0
    mask = psd_db >= threshold
    if mask.sum() < 2:
        return 0.0
    low = freqs[np.where(mask)[0][0]]
    high = freqs[np.where(mask)[0][-1]]
    return float(abs(high - low))


def _estimate_center_offset(freqs: np.ndarray, psd_db: np.ndarray) -> float:
    """Estimate DC/carrier offset from band center."""
    peak_idx = np.argmax(psd_db)
    return float(freqs[peak_idx])


def _estimate_symbol_rate(iq: np.ndarray, sample_rate: float) -> float:
    """
    Estimate symbol rate via transition-based clock detection and square-law timing estimation.
    """
    n = min(len(iq), 65536)
    if n < 4:
        return 0.0
    x = iq[:n]

    # 1. Transition-based timing estimation (detects symbol boundary clock line)
    dx = np.abs(np.diff(x))
    if np.std(dx) > 1e-4:
        D = np.abs(fft(dx - np.mean(dx)))
        half_len = len(D) // 2
        freqs_pos = np.linspace(0, sample_rate, len(D))[:half_len]
        D_half = D[:half_len]
        # Ignore low frequency near DC
        min_freq_idx = max(5, int((sample_rate / 1000) / (sample_rate / len(D))))
        D_half[:min_freq_idx] = 0
        peak_idx = int(np.argmax(D_half))
        peak_val = D_half[peak_idx]
        mean_val = np.mean(D_half)
        if peak_val > 3.0 * mean_val and freqs_pos[peak_idx] > 100:
            return float(np.clip(freqs_pos[peak_idx], sample_rate / 1000, sample_rate / 2))

    # 2. Square law fallback: |x|^2 spectrum
    x_sq = np.abs(x) ** 2
    X = np.abs(fft(x_sq - x_sq.mean()))
    half_len = len(X) // 2
    freqs_pos = np.linspace(0, sample_rate, len(X))[:half_len]
    X_half = X[:half_len]
    X_half[:5] = 0
    peak_idx = int(np.argmax(X_half))
    sym_rate = freqs_pos[peak_idx]
    # Clip to reasonable range
    sym_rate = float(np.clip(sym_rate, sample_rate / 1000, sample_rate / 2))
    return sym_rate


def _classify_modulation(
    iq: np.ndarray,
    sample_rate: float,
    symbol_rate: float,
) -> tuple[str, float, list[ModulationCandidate]]:
    """
    Modulation classification using high-order statistics and spectral features.
    Returns (best_type, confidence, all_candidates).
    """
    n = min(len(iq), 32768)
    if n < 8:
        # Too few samples for meaningful higher-order statistics
        return "BPSK", 0.0, [ModulationCandidate(name="BPSK", confidence=0.0)]
    x = iq[:n]

    # Normalize
    x = x / (np.sqrt(np.mean(np.abs(x) ** 2)) + 1e-12)

    scores: dict[str, float] = {}

    # ── Feature 1: Amplitude variance (distinguishes PSK vs QAM vs FSK) ──
    amp = np.abs(x)
    amp_var = float(np.var(amp) / (np.mean(amp) ** 2 + 1e-12))  # coefficient of variation²

    # ── Feature 2: Phase variance ──
    phase = np.angle(x)
    phase_diff = np.diff(np.unwrap(phase))
    phase_diff_var = float(np.var(phase_diff))

    # ── Feature 3: 4th-order moment (kurtosis-based) ──
    m2 = np.mean(np.abs(x) ** 2)
    m4 = np.mean(np.abs(x) ** 4)
    c40 = float(m4 / (m2 ** 2 + 1e-12))

    # ── Feature 4: Spectral peaks for FSK ──
    f, psd = sp_signal.welch(x, fs=sample_rate, nperseg=min(512, n), return_onesided=False)
    psd_shifted = fftshift(psd)
    # Count significant spectral peaks
    psd_max = float(np.max(psd_shifted)) if psd_shifted.size else 0.0
    if psd_max > 0:
        psd_norm = psd_shifted / psd_max
        from scipy.signal import find_peaks
        peaks, _ = find_peaks(psd_norm, height=0.3, distance=10)
        n_peaks = len(peaks)
    else:
        n_peaks = 0

    # ── Scoring heuristics ──
    # FSK: multiple spectral peaks, low amplitude variance
    fsk_score = 0.0
    if n_peaks >= 2:
        fsk_score += min(n_peaks / 4, 1.0) * 0.5
    if amp_var < 0.05:
        fsk_score += 0.4
    fsk_score = min(fsk_score, 0.95)
    scores["FSK2"] = fsk_score
    if n_peaks >= 4:
        scores["FSK4"] = fsk_score * 0.9

    # PSK: low amplitude variation (constant envelope), phase steps
    psk_score = 0.0
    if amp_var < 0.1:
        psk_score += 0.4
    if 1.8 < c40 < 2.2:   # BPSK kurtosis ≈ 2
        psk_score += 0.4
        scores["BPSK"] = psk_score
    elif 0.9 < c40 < 1.1:  # QPSK kurtosis ≈ 1
        psk_score += 0.35
        scores["QPSK"] = psk_score
    elif abs(c40 - 0.68) < 0.15:  # 8PSK
        scores["8PSK"] = 0.55

    # QAM: amplitude variation present, specific kurtosis
    qam_score = 0.0
    if 0.05 < amp_var < 0.5:
        qam_score += 0.35
    if abs(c40 - 1.32) < 0.2:   # QAM16 ≈ 1.32
        qam_score += 0.45
        scores["QAM16"] = qam_score
    elif abs(c40 - 1.54) < 0.2:  # QAM64 ≈ 1.54
        qam_score += 0.4
        scores["QAM64"] = qam_score

    # Ensure at least one entry
    if not scores:
        scores["BPSK"] = 0.35

    # Sort candidates
    candidates = [ModulationCandidate(name=k, confidence=v) for k, v in scores.items()]
    candidates.sort(key=lambda c: c.confidence, reverse=True)

    best = candidates[0]
    return best.name, best.confidence, candidates


def _estimate_fec(iq: np.ndarray, sample_rate: float) -> tuple[str, float]:
    """
    Heuristic FEC estimation based on signal structure.
    Returns (fec_type, confidence).
    This is a signal-level heuristic — real FEC identification
    requires decoded bit-level analysis.
    """
    n = min(len(iq), 8192)
    x = iq[:n]
    # Autocorrelation: convolutional codes introduce periodic structure
    ac = np.correlate(np.abs(x) - np.mean(np.abs(x)), np.abs(x) - np.mean(np.abs(x)), mode="full")
    ac = ac[len(ac) // 2:]
    ac = ac / (ac[0] + 1e-12)
    # Look for secondary peaks indicating redundancy
    from scipy.signal import find_peaks
    peaks, props = find_peaks(ac[1:200], height=0.15, distance=5)
    if len(peaks) > 3:
        return "convolutional", 0.52
    elif len(peaks) > 1:
        return "reed_solomon", 0.41
    return "unknown", 0.20


def _estimate_interleaving() -> tuple[str, float]:
    """
    Placeholder: interleaving estimation requires decoded bits.
    Returns low-confidence 'unknown' at signal analysis stage.
    """
    return "unknown", 0.15


def _downsample_psd(freqs: np.ndarray, psd: np.ndarray, n: int) -> tuple[np.ndarray, np.ndarray]:
    if len(freqs) <= n:
        return freqs, psd
    idx = np.linspace(0, len(freqs) - 1, n, dtype=int)
    return freqs[idx], psd[idx]


def _downsample_spectrogram(matrix: np.ndarray, max_time_bins: int, max_freq_bins: int) -> list[list[float]]:
    """Downsample spectrogram matrix for API response."""
    t_step = max(1, matrix.shape[1] // max_time_bins)
    f_step = max(1, matrix.shape[0] // max_freq_bins)
    ds = matrix[::f_step, ::t_step]
    return ds.T.tolist()  # [time][freq]
