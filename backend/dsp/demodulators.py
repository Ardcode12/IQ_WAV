"""
Demodulators: FSK, PSK, QAM families.
All demodulators return (symbols, soft_bits, constellation_points).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np
from scipy import signal as sp_signal


@dataclass
class DemodResult:
    modulation: str
    symbols: np.ndarray           # Integer symbol indices
    soft_bits: np.ndarray         # Float soft decisions
    hard_bits: np.ndarray         # Binary 0/1 array
    constellation: list[complex]  # IQ scatter points (downsampled)
    bit_count: int
    symbol_count: int
    evm_rms: float                # Error Vector Magnitude %


def demodulate(
    iq: np.ndarray,
    modulation: str,
    sample_rate: float,
    symbol_rate: float,
    carrier_freq: float = 0.0,
    deviation: float = 0.0,
    progress_cb=None,
) -> DemodResult:
    """
    Top-level demodulation dispatcher.
    modulation: BPSK | QPSK | 8PSK | QAM16 | QAM64 | FSK2 | FSK4
                | CPFSK | GFSK (mapped to binary FSK)
    """
    def _cb(p, m):
        if progress_cb: progress_cb(p, m)

    mod = modulation.upper()
    # None-safe parameters (API payloads may send explicit nulls)
    carrier_freq = carrier_freq or 0.0
    deviation = deviation or 0.0
    symbol_rate = symbol_rate or (sample_rate / 8)
    _cb(10, f"Starting {mod} demodulator…")

    # Remove carrier offset
    if abs(carrier_freq) > 1.0:
        iq = _remove_carrier(iq, carrier_freq, sample_rate)

    _cb(25, "Timing recovery…")
    # Downsample to ~1 sample per symbol
    ratio = sample_rate / symbol_rate
    sps = max(2, int(round(ratio)))
    exact = abs(ratio - round(ratio)) < 0.02
    iq_sync = _timing_recovery(iq, sps, exact=exact)

    _cb(50, "Demodulating…")
    if mod in ("CPFSK", "GFSK"):
        # No dedicated CPFSK/GFSK demodulator yet — use binary FSK.
        result = _demod_fsk(iq_sync, sample_rate, symbol_rate, 2, deviation)
    elif mod.startswith("FSK"):
        order = int(mod[3:]) if len(mod) > 3 else 2
        result = _demod_fsk(iq_sync, sample_rate, symbol_rate, order, deviation)
    elif mod in ("BPSK", "QPSK", "8PSK"):
        result = _demod_psk(iq_sync, mod)
    elif mod.startswith("QAM"):
        order = int(mod[3:]) if len(mod) > 3 else 16
        result = _demod_qam(iq_sync, order)
    else:
        raise ValueError(f"Unknown modulation: {modulation}")

    _cb(100, "Demodulation complete")
    return result


# ─────────────────────────────────────────────────────────────────────────────
# Helper: carrier removal
# ─────────────────────────────────────────────────────────────────────────────

def _remove_carrier(iq: np.ndarray, freq_offset: float, sample_rate: float) -> np.ndarray:
    t = np.arange(len(iq)) / sample_rate
    return iq * np.exp(-1j * 2 * np.pi * freq_offset * t)


# ─────────────────────────────────────────────────────────────────────────────
# Helper: symbol timing recovery (Gardner TED + simple decimation)
# ─────────────────────────────────────────────────────────────────────────────

def _timing_recovery(iq: np.ndarray, sps: int, exact: bool = False) -> np.ndarray:
    """
    Decimate to 1 sample/symbol with timing-phase selection.

    When sample_rate/symbol_rate is (near) integer we try every decimation phase
    and pick the one with the strongest symbol alignment — this avoids the
    group-delay misalignment introduced by resample_poly. Non-integer ratios
    fall back to polyphase resampling.
    """
    iq = np.asarray(iq, dtype=np.complex64)
    sps = max(1, int(sps))

    if not exact or sps <= 1 or len(iq) < 4 * sps:
        return sp_signal.resample_poly(iq, 1, sps).astype(np.complex64)

    best_phase = 0
    best_metric = -1.0
    for p in range(sps):
        dec = iq[p::sps]
        if dec.size < 8:
            continue
        mag = np.abs(dec)
        nz = mag > 1e-9
        if nz.sum() < 8:
            continue
        unit = dec[nz] / mag[nz]
        # 4th-power phase concentration: maximised when samples sit on PSK symbols
        metric = float(np.abs(np.mean(unit ** 4)))
        if metric > best_metric:
            best_metric = metric
            best_phase = p

    return iq[best_phase::sps].astype(np.complex64)


# ─────────────────────────────────────────────────────────────────────────────
# FSK demodulator
# ─────────────────────────────────────────────────────────────────────────────

def _demod_fsk(iq: np.ndarray, sample_rate: float, symbol_rate: float, order: int, deviation: float) -> DemodResult:
    """
    Frequency discriminator FSK demodulator.
    Differentiates phase to get instantaneous frequency, then thresholds.
    """
    # Instantaneous frequency via phase difference
    phase = np.angle(iq)
    freq = np.diff(np.unwrap(phase)) * sample_rate / (2 * np.pi)

    if order == 2:
        # Binary: positive = 1, negative = 0
        threshold = np.median(freq)
        symbols = (freq >= threshold).astype(np.int8)
        soft_bits = (freq - threshold) / (np.std(freq) + 1e-12)
        hard_bits = symbols
        bits_per_sym = 1
    else:
        # M-ary: quantize to `order` levels
        levels = np.linspace(freq.min(), freq.max(), order + 1)[1:-1]
        symbols = np.digitize(freq, levels).astype(np.int8)
        hard_bits = _gray_to_bits(symbols, order)
        soft_bits = freq / (freq.std() + 1e-12)
        bits_per_sym = int(np.log2(order))

    # Constellation: just use real freq on real axis (FSK is non-IQ constellation)
    constellation = [complex(f, 0) for f in freq[:min(len(freq), 4096)]]
    evm = _compute_evm_fsk(freq, order)

    return DemodResult(
        modulation=f"FSK{order}",
        symbols=symbols,
        soft_bits=soft_bits.astype(np.float32),
        hard_bits=hard_bits,
        constellation=constellation,
        bit_count=len(hard_bits),
        symbol_count=len(symbols),
        evm_rms=evm,
    )


# ─────────────────────────────────────────────────────────────────────────────
# PSK demodulator
# ─────────────────────────────────────────────────────────────────────────────

def _demod_psk(iq: np.ndarray, modulation: str) -> DemodResult:
    """Phase-based PSK demodulator with AWGN soft decisions."""
    orders = {"BPSK": 2, "QPSK": 4, "8PSK": 8}
    M = orders[modulation]
    bits_per_sym = int(np.log2(M))

    # Carrier phase recovery: rotate to align constellation
    # Use 4th-power method for QPSK, 2nd for BPSK
    power = M if M <= 4 else 8
    iq_power = iq ** power
    avg_phase = np.angle(np.mean(iq_power)) / power
    iq_corr = iq * np.exp(-1j * avg_phase)

    # Normalize
    iq_corr = iq_corr / (np.sqrt(np.mean(np.abs(iq_corr) ** 2)) + 1e-12)

    # Decision: find closest constellation point
    ref_phases = np.array([2 * np.pi * k / M for k in range(M)])
    ref_points = np.exp(1j * ref_phases)

    symbols = np.zeros(len(iq_corr), dtype=np.int32)
    for i, sample in enumerate(iq_corr):
        dists = np.abs(sample - ref_points)
        symbols[i] = np.argmin(dists)

    # Gray code bit mapping
    hard_bits = _psk_symbols_to_bits(symbols, M)

    # Soft decisions: phase error from decision
    decided_phases = ref_phases[symbols]
    actual_phases = np.angle(iq_corr)
    soft_bits = (actual_phases - decided_phases).astype(np.float32)

    # Constellation points for display
    constellation = iq_corr[:min(len(iq_corr), 4096)].tolist()

    evm = _compute_evm(iq_corr, ref_points[symbols])

    return DemodResult(
        modulation=modulation,
        symbols=symbols,
        soft_bits=soft_bits,
        hard_bits=hard_bits,
        constellation=constellation,
        bit_count=len(hard_bits),
        symbol_count=len(symbols),
        evm_rms=evm,
    )


# ─────────────────────────────────────────────────────────────────────────────
# QAM demodulator
# ─────────────────────────────────────────────────────────────────────────────

def _demod_qam(iq: np.ndarray, order: int) -> DemodResult:
    """Rectangular QAM demodulator."""
    bits_per_sym = int(np.log2(order))
    sqrt_M = int(np.sqrt(order))

    # Normalize to unit average power
    iq_norm = iq / (np.sqrt(np.mean(np.abs(iq) ** 2)) + 1e-12)
    scale = np.sqrt(2 * (sqrt_M - 1) / 3)
    iq_norm = iq_norm * scale

    # Rectangular decision
    levels = np.arange(-(sqrt_M - 1), sqrt_M, 2, dtype=float)  # e.g. -3,-1,1,3 for 16QAM
    I = np.real(iq_norm)
    Q = np.imag(iq_norm)

    I_sym = np.array([np.argmin(np.abs(v - levels)) for v in I], dtype=np.int32)
    Q_sym = np.array([np.argmin(np.abs(v - levels)) for v in Q], dtype=np.int32)

    symbols = I_sym * sqrt_M + Q_sym

    # Reconstruct ideal points for EVM
    I_ideal = levels[I_sym]
    Q_ideal = levels[Q_sym]
    ideal_points = I_ideal + 1j * Q_ideal

    evm = _compute_evm(iq_norm, ideal_points)

    # Bits: Gray-coded per I and Q axis
    I_bits = _gray_to_bits(I_sym, sqrt_M)
    Q_bits = _gray_to_bits(Q_sym, sqrt_M)
    hard_bits = np.empty(len(I_bits) + len(Q_bits), dtype=np.int8)
    hard_bits[0::2] = I_bits
    hard_bits[1::2] = Q_bits

    soft_bits = np.concatenate([np.real(iq_norm), np.imag(iq_norm)]).astype(np.float32)
    constellation = iq_norm[:min(len(iq_norm), 4096)].tolist()

    return DemodResult(
        modulation=f"QAM{order}",
        symbols=symbols,
        soft_bits=soft_bits,
        hard_bits=hard_bits,
        constellation=constellation,
        bit_count=len(hard_bits),
        symbol_count=len(symbols),
        evm_rms=evm,
    )


# ─────────────────────────────────────────────────────────────────────────────
# Utility functions
# ─────────────────────────────────────────────────────────────────────────────

def _gray_to_bits(symbols: np.ndarray, M: int) -> np.ndarray:
    """Convert integer symbols to Gray-coded binary bits."""
    bits_per = int(np.log2(M))
    gray = symbols ^ (symbols >> 1)
    result = []
    for g in gray:
        for b in range(bits_per - 1, -1, -1):
            result.append((g >> b) & 1)
    return np.array(result, dtype=np.int8)


def _psk_symbols_to_bits(symbols: np.ndarray, M: int) -> np.ndarray:
    bits_per = int(np.log2(M))
    gray = symbols ^ (symbols >> 1)
    result = []
    for g in gray:
        for b in range(bits_per - 1, -1, -1):
            result.append((int(g) >> b) & 1)
    return np.array(result, dtype=np.int8)


def _compute_evm(received: np.ndarray, ideal: np.ndarray) -> float:
    """RMS Error Vector Magnitude in percent."""
    err = received - ideal
    rms_err = np.sqrt(np.mean(np.abs(err) ** 2))
    rms_ref = np.sqrt(np.mean(np.abs(ideal) ** 2))
    return float(100 * rms_err / (rms_ref + 1e-12))


def _compute_evm_fsk(freq: np.ndarray, order: int) -> float:
    levels = np.linspace(freq.min(), freq.max(), order)
    quantized = np.array([levels[np.argmin(np.abs(f - levels))] for f in freq])
    return float(100 * np.sqrt(np.mean((freq - quantized) ** 2)) / (np.std(levels) + 1e-12))
