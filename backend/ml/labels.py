"""Class labels, demodulator mapping and confidence thresholds for V3."""
from __future__ import annotations

# Exact class order the V3 checkpoint was trained with.
CLASSES: list[str] = [
    "BPSK",
    "QPSK",
    "8PSK",
    "CPFSK",
    "GFSK",
    "QAM16",
    "QAM64",
]

# Maps a predicted modulation to a key accepted by dsp.demodulators.demodulate().
# CPFSK/GFSK have no dedicated demodulator yet, so they fall back to the generic
# binary FSK demodulator.
DEMODULATOR_MAP: dict[str, str] = {
    "BPSK": "BPSK",
    "QPSK": "QPSK",
    "8PSK": "8PSK",
    "CPFSK": "FSK2",
    "GFSK": "FSK2",
    "QAM16": "QAM16",
    "QAM64": "QAM64",
}

# Confidence tiers for the aggregated prediction.
CONFIDENCE_HIGH = 0.70
CONFIDENCE_LOW = 0.50

UNKNOWN_LABEL = "Unknown"


def confidence_level(confidence: float) -> str:
    if confidence >= CONFIDENCE_HIGH:
        return "high"
    if confidence >= CONFIDENCE_LOW:
        return "medium"
    return "low"


def resolve_demodulator(modulation: str) -> str | None:
    """Return the demodulator key for a predicted class, or None if unknown."""
    return DEMODULATOR_MAP.get(modulation.upper())
