"""
Generate IQ/WAV signals WITH real FEC encoding + interleaving.
These are designed so the IQ_Wave FEC/Interleaving detector actually works.

Chain: message -> FEC encode (convolutional K=7) -> block interleave -> BPSK modulate -> IQ/WAV

KEY FIX:
  IQ files are TRUE BASEBAND BPSK (I=±1, Q≈0) — no embedded audio carrier.
  The old version had a 1200 Hz carrier inside the IQ, making the ML
  classifier see CPFSK instead of BPSK. Baseband IQ is what a real SDR
  receiver outputs after downconversion.

Run from repo root:
    cd /media/arnald/Projects/IQ_Wave
    python scratch/generate_fec_signals.py
"""

import sys
import os
import wave

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))

from dsp.fec import fec_encode
from dsp.interleavers import interleave

# ─── Output directory ────────────────────────────────────────────────────────
OUT_DIR = os.path.join(os.path.dirname(__file__), '..', 'backend', 'uploads', 'fec_demo')
os.makedirs(OUT_DIR, exist_ok=True)

np.random.seed(42)

# ─── WAV parameters (audio-domain BPSK — 1200 Hz carrier) ───────────────────
WAV_FS      = 48_000
WAV_CARRIER = 1_200
WAV_SR      = 1_200
WAV_SPS     = WAV_FS // WAV_SR   # 40 samples/symbol

# ─── IQ parameters (TRUE baseband — no carrier) ─────────────────────────────
IQ_FS       = 48_000    # Hz
IQ_SR       = 4_800     # Baud
IQ_SPS      = IQ_FS // IQ_SR  # 10 samples/symbol

# ─── Signal definitions ──────────────────────────────────────────────────────
SIGNALS = [
    {
        "name": "fec1_conv_K7_block8x8_BPSK",
        "message": "JAI HIND: Indian Army Strike Group Alpha – Grid 27N secured.",
        "fec": "viterbi",
        "fec_params": {"constraint_length": 7, "polynomials": [0o171, 0o133]},
        "interleave_scheme": "block",
        "interleave_params": {"rows": 8, "cols": 8},
    },
    {
        "name": "fec2_conv_K7_block16x8_BPSK",
        "message": "BHARAT MATA KI JAY: Encrypted beacon – Northern Command CubeSat uplink ready.",
        "fec": "viterbi",
        "fec_params": {"constraint_length": 7, "polynomials": [0o171, 0o133]},
        "interleave_scheme": "block",
        "interleave_params": {"rows": 16, "cols": 8},
    },
    {
        "name": "fec3_conv_K3_conv_depth5_BPSK",
        "message": "OPERATION SHIELD: Satellite telemetry healthy – all systems nominal.",
        "fec": "viterbi",
        "fec_params": {"constraint_length": 3, "polynomials": [0o5, 0o7]},
        "interleave_scheme": "convolutional",
        "interleave_params": {"depth": 5},
    },
    {
        "name": "fec4_conv_K7_pseudo_random_BPSK",
        "message": "ARMY OF INDIA – Tactical RF link established. Frequency hop sequence locked.",
        "fec": "viterbi",
        "fec_params": {"constraint_length": 7, "polynomials": [0o171, 0o133]},
        "interleave_scheme": "pseudo_random",
        "interleave_params": {"seed": 7},
    },
    {
        "name": "fec5_conv_K7_no_interleave_BPSK",
        "message": "EUREKA26: IQ_Wave FEC detection demo – no interleaving baseline test.",
        "fec": "viterbi",
        "fec_params": {"constraint_length": 7, "polynomials": [0o171, 0o133]},
        "interleave_scheme": "none",
        "interleave_params": {},
    },
]


# ─── DSP helpers ─────────────────────────────────────────────────────────────

def text_to_bits(text: str) -> np.ndarray:
    raw = text.encode("utf-8")
    return np.unpackbits(np.frombuffer(raw, dtype=np.uint8)).astype(np.int8)


def raised_cosine(sps: int, rolloff: float = 0.35, span: int = 6) -> np.ndarray:
    """Raised-cosine FIR pulse shaping filter."""
    n = np.arange(-span * sps // 2, span * sps // 2 + 1, dtype=float)
    h = np.zeros(len(n))
    for i, t in enumerate(n / sps):
        if t == 0.0:
            h[i] = 1.0
        elif rolloff != 0 and abs(t) == 1.0 / (2 * rolloff):
            h[i] = (np.pi / 4) * np.sinc(1.0 / (2 * rolloff))
        else:
            num = np.sinc(t) * np.cos(np.pi * rolloff * t)
            den = 1.0 - (2.0 * rolloff * t) ** 2
            h[i] = num / den if abs(den) > 1e-10 else 0.0
    h /= (np.sum(np.abs(h)) + 1e-12)
    return h.astype(np.float32)


def bpsk_baseband_iq(bits: np.ndarray, sps: int, snr_db: float = 25.0) -> np.ndarray:
    """
    True baseband BPSK: bit 0 → +1+0j, bit 1 → -1+0j.
    Pulse-shaped with raised-cosine + AWGN noise.
    No embedded carrier — the ML classifier will see BPSK correctly.
    """
    symbols = np.where(bits == 0, 1.0, -1.0).astype(np.float32)

    # Upsample
    up = np.zeros(len(symbols) * sps, dtype=np.float32)
    up[::sps] = symbols

    # Pulse shaping
    h = raised_cosine(sps, rolloff=0.35, span=6)
    shaped = np.convolve(up, h, mode='same')

    # AWGN
    sig_pwr = float(np.mean(shaped ** 2)) or 1.0
    n_pwr = sig_pwr / (10 ** (snr_db / 10))
    sigma = float(np.sqrt(n_pwr / 2))
    ni = np.random.normal(0, sigma, len(shaped)).astype(np.float32)
    nq = np.random.normal(0, sigma, len(shaped)).astype(np.float32)

    return ((shaped + ni) + 1j * nq).astype(np.complex64)


def bpsk_audio_wav(bits: np.ndarray, sps: int, fc: float, fs: float) -> np.ndarray:
    """BPSK on an audio carrier — for listening / WAV upload."""
    symbols = np.where(bits == 0, 1.0, -1.0)
    baseband = np.repeat(symbols, sps)
    t = np.arange(len(baseband)) / fs
    return (baseband * np.cos(2 * np.pi * fc * t)).astype(np.float32)


def save_wav(sig: np.ndarray, path: str, fs: int):
    peak = np.max(np.abs(sig))
    if peak > 0:
        sig = sig / peak
    pcm = (sig * 32767).astype(np.int16)
    with wave.open(path, 'w') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(fs)
        wf.writeframes(pcm.tobytes())


def save_iq(iq: np.ndarray, path: str):
    iq = iq.astype(np.complex64)
    arr = np.empty(len(iq) * 2, dtype=np.float32)
    arr[0::2] = iq.real
    arr[1::2] = iq.imag
    arr.tofile(path)


# ─── Main ────────────────────────────────────────────────────────────────────

print("=" * 65)
print("IQ_Wave FEC Signal Generator  (true baseband IQ)")
print("=" * 65)

for sig in SIGNALS:
    name  = sig["name"]
    msg   = sig["message"]
    fec   = sig["fec"]
    fp    = sig["fec_params"]
    il    = sig["interleave_scheme"]
    ip    = sig["interleave_params"]

    print(f"\n[{name}]")
    print(f"  Msg : {msg[:65]}…" if len(msg) > 65 else f"  Msg : {msg}")

    # 1. text → bits
    raw_bits = text_to_bits(msg)

    # 2. FEC encode
    try:
        enc = fec_encode(raw_bits, scheme=fec,
                         constraint_length=fp.get("constraint_length", 7),
                         polynomials=fp.get("polynomials"))
    except Exception as e:
        print(f"  ⚠ FEC failed: {e}")
        enc = raw_bits
    print(f"  Bits: raw={len(raw_bits)} → FEC={len(enc)}")

    # 3. Interleave
    if il != "none":
        n = (ip.get("rows", 8) * ip.get("cols", 8) if il == "block"
             else ip.get("depth", 5) if il == "convolutional" else 1)
        pad = (n - len(enc) % n) % n
        padded = np.concatenate([enc, np.zeros(pad, dtype=np.int8)])
        try:
            tx_bits = interleave(padded, il, **ip)
        except Exception as e:
            print(f"  ⚠ Interleave failed: {e}")
            tx_bits = padded
    else:
        tx_bits = enc
    print(f"  TX bits after interleave: {len(tx_bits)}")

    # 4. WAV (audio carrier BPSK for listening)
    wav_sig  = bpsk_audio_wav(tx_bits, WAV_SPS, WAV_CARRIER, WAV_FS)
    wav_path = os.path.join(OUT_DIR, f"{name}.wav")
    save_wav(wav_sig, wav_path, WAV_FS)
    print(f"  ✅ WAV : {os.path.basename(wav_path)}  ({len(wav_sig)/WAV_FS:.2f}s)")

    # 5. IQ (TRUE baseband — no carrier — correct for ML)
    iq_sig  = bpsk_baseband_iq(tx_bits, IQ_SPS, snr_db=25.0)
    iq_path = os.path.join(OUT_DIR, f"{name}.iq")
    save_iq(iq_sig, iq_path)
    print(f"  ✅ IQ  : {os.path.basename(iq_path)}  "
          f"({len(iq_sig)} samples @ {IQ_FS//1000} kS/s)  "
          f"[BASEBAND — will classify as BPSK]")

print("\n" + "=" * 65)
print(f"Generated {len(SIGNALS)} signal pairs  →  {OUT_DIR}")
print()
print("Workflow in IQ_Wave:")
print("  1. Upload .iq file  →  Detect Parameters  (expect BPSK, NOT CPFSK)")
print("  2. Demodulate  (select BPSK)")
print("  3. FEC / Interleave  →  'Auto-Identify FEC & Interleaving'")
print()
print("Expected detections:")
for s in SIGNALS:
    il = s["interleave_scheme"]
    print(f"  {s['name']}")
    print(f"    FEC: convolutional 100%  |  Interleaving: {il}")
print("=" * 65)
