"""
Signal ingestion: load .wav and raw .iq files into a common SignalData container.
Supports chunked reading for large files.
"""
from __future__ import annotations

import os
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Iterator

import numpy as np


@dataclass
class SignalData:
    """Unified container for I/Q signal data."""
    iq: np.ndarray           # Complex64 array: I + jQ
    sample_rate: float       # Samples per second
    center_freq: float = 0.0 # Hz (0 if unknown)
    file_type: str = "iq"    # 'wav' | 'iq'
    source_path: str = ""
    num_samples: int = field(init=False)
    duration_seconds: float = field(init=False)

    def __post_init__(self):
        self.num_samples = len(self.iq)
        self.duration_seconds = self.num_samples / self.sample_rate if self.sample_rate > 0 else 0.0


def load_signal(
    path: str,
    file_type: str = "auto",
    sample_rate_hint: Optional[float] = None,
    center_freq_hint: float = 0.0,
    iq_format: str = "float32",  # float32 | int16 | int8
    max_samples: Optional[int] = None,
) -> SignalData:
    """
    Load a signal file and return a SignalData object.

    Parameters
    ----------
    path          : Absolute path to the file.
    file_type     : 'wav', 'iq', or 'auto' (detect from extension).
    sample_rate_hint : Override sample rate (required for raw .iq if not in SigMF).
    center_freq_hint : Known center frequency in Hz.
    iq_format     : Raw IQ sample dtype.
    max_samples   : If set, only load this many samples (for preview/downsampling).
    """
    p = Path(path)
    if file_type == "auto":
        file_type = _detect_file_type(p)

    # Try to read SigMF metadata sidecar
    sigmf_meta = _load_sigmf_meta(p)
    if sigmf_meta:
        cap = sigmf_meta.get("global", {})
        if not sample_rate_hint:
            sample_rate_hint = cap.get("core:sample_rate")
        if not center_freq_hint:
            center_freq_hint = sigmf_meta.get("captures", [{}])[0].get("core:frequency", 0.0)

    if file_type == "wav":
        return _load_wav(p, center_freq_hint, max_samples)
    else:
        return _load_iq(p, sample_rate_hint or 1_000_000.0, center_freq_hint, iq_format, max_samples)


def _detect_file_type(p: Path) -> str:
    ext = p.suffix.lower()
    if ext == ".wav":
        return "wav"
    return "iq"


def _load_sigmf_meta(p: Path) -> Optional[dict]:
    """Look for a .sigmf-meta sidecar file next to the signal file."""
    meta_path = p.with_suffix(".sigmf-meta")
    if not meta_path.exists():
        meta_path = p.parent / (p.stem + ".sigmf-meta")
    if meta_path.exists():
        try:
            with open(meta_path) as f:
                return json.load(f)
        except Exception:
            pass
    return None


def _load_wav(p: Path, center_freq: float, max_samples: Optional[int]) -> SignalData:
    try:
        import soundfile as sf
        data, sr = sf.read(str(p), dtype="float32", always_2d=True)
    except ImportError:
        # Fallback: scipy.io.wavfile
        from scipy.io import wavfile
        sr, data = wavfile.read(str(p))
        data = data.astype(np.float32)
        if data.max() > 1.0:
            data = data / 32768.0
        if data.ndim == 1:
            data = data[:, np.newaxis]

    if max_samples:
        data = data[:max_samples]

    if data.shape[1] >= 2:
        # Stereo → treat Left=I, Right=Q
        iq = data[:, 0] + 1j * data[:, 1]
    else:
        # Mono → treat as real signal, set Q=0
        iq = data[:, 0].astype(np.complex64)

    iq = iq.astype(np.complex64)
    return SignalData(iq=iq, sample_rate=float(sr), center_freq=center_freq, file_type="wav", source_path=str(p))


def _load_iq(
    p: Path,
    sample_rate: float,
    center_freq: float,
    iq_format: str,
    max_samples: Optional[int],
) -> SignalData:
    dtype_map = {
        "float32": np.float32,
        "int16": np.int16,
        "int8": np.int8,
    }
    dtype = dtype_map.get(iq_format, np.float32)

    raw = np.fromfile(str(p), dtype=dtype)

    # Scale integer formats to [-1, 1]
    if iq_format == "int16":
        raw = raw.astype(np.float32) / 32768.0
    elif iq_format == "int8":
        raw = raw.astype(np.float32) / 128.0

    # Interleaved: [I0, Q0, I1, Q1, ...]
    if raw.size % 2 != 0:
        raw = raw[:-1]
    n_samples = raw.size // 2
    if max_samples:
        n_samples = min(n_samples, max_samples)

    raw = raw[: n_samples * 2]
    iq = (raw[0::2] + 1j * raw[1::2]).astype(np.complex64)

    return SignalData(iq=iq, sample_rate=sample_rate, center_freq=center_freq, file_type="iq", source_path=str(p))


def load_signal_chunked(
    path: str,
    chunk_samples: int = 1_048_576,  # 1M samples per chunk
    file_type: str = "auto",
    sample_rate_hint: float = 1_000_000.0,
    iq_format: str = "float32",
) -> Iterator[np.ndarray]:
    """
    Generator that yields complex64 chunks from a large IQ file without loading it all.
    Useful for streaming processing of GB-scale captures.
    """
    p = Path(path)
    if file_type == "auto":
        file_type = _detect_file_type(p)

    if file_type == "wav":
        try:
            import soundfile as sf
            with sf.SoundFile(str(p)) as f:
                while True:
                    data = f.read(chunk_samples, dtype="float32", always_2d=True)
                    if len(data) == 0:
                        break
                    if data.shape[1] >= 2:
                        yield (data[:, 0] + 1j * data[:, 1]).astype(np.complex64)
                    else:
                        yield data[:, 0].astype(np.complex64)
        except ImportError:
            sig = _load_wav(p, 0.0, None)
            for i in range(0, len(sig.iq), chunk_samples):
                yield sig.iq[i:i + chunk_samples]
    else:
        dtype_map = {"float32": np.float32, "int16": np.int16, "int8": np.int8}
        dtype = dtype_map.get(iq_format, np.float32)
        items_per_chunk = chunk_samples * 2  # I and Q interleaved

        with open(str(p), "rb") as f:
            while True:
                raw = np.frombuffer(f.read(items_per_chunk * dtype().itemsize), dtype=dtype)
                if raw.size == 0:
                    break
                if iq_format == "int16":
                    raw = raw.astype(np.float32) / 32768.0
                elif iq_format == "int8":
                    raw = raw.astype(np.float32) / 128.0
                n = (raw.size // 2) * 2
                raw = raw[:n]
                yield (raw[0::2] + 1j * raw[1::2]).astype(np.complex64)
