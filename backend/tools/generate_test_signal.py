#!/usr/bin/env python3
"""
Generate a controlled ground-truth signal for end-to-end validation.

Chain:  text -> UTF-8 -> bits -> convolutional FEC -> block interleave
        -> QPSK -> raised-cosine shaping -> (optional AWGN) -> stereo WAV

Run from the backend directory:
    python tools/generate_test_signal.py --text NIVEDHA --snr 20 \
        --out uploads/test_nivedha_qpsk.wav
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Allow running directly: add the backend package root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
from scipy import signal as sp
import soundfile as sf

from dsp.fec import fec_encode
from dsp.interleavers import block_interleave

DEFAULT_POLYS = [0o171, 0o133]  # NASA rate-1/2, K=7


def text_to_bits(text: str) -> np.ndarray:
    data = text.encode("utf-8")
    return np.unpackbits(np.frombuffer(data, dtype=np.uint8)).astype(np.int8)


def qpsk_modulate(bits: np.ndarray) -> np.ndarray:
    if len(bits) % 2:
        bits = np.concatenate([bits, np.zeros(1, dtype=np.int8)])
    pairs = bits.reshape(-1, 2)
    gray = (pairs[:, 0] << 1) | pairs[:, 1]
    symbols = gray ^ (gray >> 1)          # inverse of the decoder's Gray mapping
    return np.exp(1j * 2 * np.pi * symbols / 4)


def raise_cosine_pulse(sps: int, rolloff: float) -> np.ndarray:
    t = np.arange(-4 * sps, 4 * sps + 1)
    h = np.sinc(t / sps) * np.cos(np.pi * rolloff * t / sps) / (1 - (2 * rolloff * t / sps) ** 2 + 1e-9)
    return h / np.sqrt((h ** 2).sum())


def generate(
    text: str = "NIVEDHA",
    sample_rate: float = 48000.0,
    symbol_rate: float = 6000.0,
    snr_db: float | None = None,
    rows: int = 16,
    cols: int = 16,
    rolloff: float = 0.35,
    seed: int = 0,
) -> tuple[np.ndarray, float, dict]:
    sps = int(round(sample_rate / symbol_rate))

    bits = text_to_bits(text)
    encoded = fec_encode(bits, "viterbi", constraint_length=7, polynomials=DEFAULT_POLYS)
    interleaved = block_interleave(encoded, rows=rows, cols=cols)

    symbols = qpsk_modulate(interleaved)
    up = np.zeros(len(symbols) * sps, dtype=complex)
    up[::sps] = symbols
    iq = np.convolve(up, raise_cosine_pulse(sps, rolloff), mode="same")

    if snr_db is not None:
        rng = np.random.default_rng(seed)
        p = float(np.mean(np.abs(iq) ** 2))
        noise = np.sqrt(p * 10 ** (-snr_db / 10)) * (rng.standard_normal(len(iq)) + 1j * rng.standard_normal(len(iq)))
        iq = iq + noise

    ground_truth = {
        "message": text,
        "modulation": "QPSK",
        "fec": "convolutional",
        "fec_rate": "1/2",
        "fec_polynomials": DEFAULT_POLYS,
        "interleaving": "block",
        "interleaving_rows": rows,
        "interleaving_cols": cols,
        "sample_rate": sample_rate,
        "samples_per_symbol": sps,
        "snr_db": snr_db,
        "bit_count": int(len(interleaved)),
    }
    return iq.astype(np.complex64), sample_rate, ground_truth


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate a controlled IQ test signal (stereo WAV).")
    ap.add_argument("--text", default="NIVEDHA")
    ap.add_argument("--sample-rate", type=float, default=48000.0)
    ap.add_argument("--symbol-rate", type=float, default=6000.0)
    ap.add_argument("--snr", type=float, default=None, help="AWGN SNR in dB (omit for clean)")
    ap.add_argument("--rows", type=int, default=16)
    ap.add_argument("--cols", type=int, default=16)
    ap.add_argument("--rolloff", type=float, default=0.35)
    ap.add_argument("--out", required=True, help="Output .wav path")
    args = ap.parse_args()

    iq, sr, gt = generate(
        text=args.text, sample_rate=args.sample_rate, symbol_rate=args.symbol_rate,
        snr_db=args.snr, rows=args.rows, cols=args.cols, rolloff=args.rolloff,
    )

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    stereo = np.stack([iq.real, iq.imag], axis=1).astype(np.float32)
    sf.write(str(out), stereo, int(sr))

    meta_path = out.with_name(out.stem + ".ground_truth.json")
    meta_path.write_text(json.dumps(gt, indent=2))

    print(f"Wrote {out}  ({len(iq)} samples, {sr:.0f} Hz)")
    print(f"Wrote {meta_path}")
    print(f"Ground truth: {gt['message']} | {gt['modulation']} | {gt['fec']} {gt['fec_rate']} | {gt['interleaving']} {args.rows}x{args.cols}")


if __name__ == "__main__":
    main()
