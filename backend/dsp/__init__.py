"""
IQ_Wave DSP Module
==================
Framework-agnostic signal processing pipeline.
All functions operate on NumPy arrays — no FastAPI/SQLAlchemy dependencies.
"""

from .ingest import load_signal, SignalData
from .parameter_estimation import estimate_parameters, compute_spectrogram, compute_psd
from .demodulators import demodulate
from .deinterleavers import deinterleave
from .fec import fec_decode, fec_encode
from .correlator import correlate_sync_words
from .signal_id import identify_fec_and_interleaving

__all__ = [
    "load_signal",
    "SignalData",
    "estimate_parameters",
    "compute_spectrogram",
    "compute_psd",
    "demodulate",
    "deinterleave",
    "fec_decode",
    "fec_encode",
    "correlate_sync_words",
    "identify_fec_and_interleaving",
]
