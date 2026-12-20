"""
V3 inference service.

Loads the trained checkpoint once per process, then classifies long IQ streams
by sliding-window inference with probability aggregation. No training and no
augmentation is performed here.
"""
from __future__ import annotations

import threading
from pathlib import Path

import numpy as np

from .labels import (
    CLASSES,
    UNKNOWN_LABEL,
    confidence_level,
)
from .preprocessing import (
    HOP,
    WINDOW,
    create_v3_features,
    sliding_windows,
)
from .v3_model import ModelV3

DEFAULT_MODEL_PATH = Path(__file__).resolve().parents[1] / "model" / "best_modulation_model_v3.pth"
BATCH_SIZE = 256

_model = None
_model_path: str | None = None
_device: str = "cpu"
_classes: list[str] = list(CLASSES)
_best_val_accuracy: float | None = None
_load_error: str | None = None
_lock = threading.Lock()


def _resolve_settings(model_path, device):
    """Best-effort read of app settings without hard-coupling the ml package."""
    path = model_path
    dev = device
    try:
        from app.config import get_settings
        s = get_settings()
        if path is None:
            path = s.ml_model_path
        if dev is None:
            dev = s.ml_device
    except Exception:
        pass
    return path or str(DEFAULT_MODEL_PATH), (dev or "cpu")


def load_model(model_path=None, device=None, force: bool = False):
    """Load (or return the cached) V3 model. Thread-safe."""
    global _model, _model_path, _device, _classes, _best_val_accuracy, _load_error

    path, dev = _resolve_settings(model_path, device)

    with _lock:
        if _model is not None and not force and _model_path == path:
            return _model

        try:
            import torch
        except ImportError as exc:  # pragma: no cover - env issue
            _load_error = f"PyTorch is not installed: {exc}"
            raise RuntimeError(_load_error) from exc

        if not Path(path).exists():
            _load_error = f"Model file not found: {path}"
            raise FileNotFoundError(_load_error)

        ckpt = torch.load(path, map_location=dev, weights_only=False)
        state = ckpt.get("model_state_dict", ckpt) if isinstance(ckpt, dict) else ckpt
        classes = list(ckpt.get("classes", CLASSES)) if isinstance(ckpt, dict) else list(CLASSES)

        model = ModelV3(num_classes=len(classes))
        model.load_state_dict(state)  # strict: raises on any mismatch
        model.eval()
        model.to(dev)

        _model = model
        _model_path = path
        _device = dev
        _classes = classes
        _best_val_accuracy = (
            ckpt.get("best_val_accuracy") if isinstance(ckpt, dict) else None
        )
        _load_error = None
        return _model


def model_info() -> dict:
    return {
        "path": _model_path,
        "device": _device,
        "classes": list(_classes),
        "best_val_accuracy": _best_val_accuracy,
        "loaded": _model is not None,
        "error": _load_error,
    }


def predict_modulation(
    iq: np.ndarray,
    model_path=None,
    device=None,
    window: int = WINDOW,
    hop: int = HOP,
) -> dict:
    """
    Classify a complex IQ stream.

    Returns a dict with the aggregated prediction:
        {
          "modulation": "QPSK" | "Unknown",
          "predicted_class": "QPSK",
          "confidence": 0.89,
          "confidence_level": "high",
          "probabilities": {"BPSK": 0.02, ...},
          "windows_analyzed": 742,
          "model": {...},
        }
    """
    import torch

    iq = np.asarray(iq)
    if iq.ndim != 1:
        iq = iq.reshape(-1)
    if len(iq) == 0:
        raise ValueError("empty signal")

    model = load_model(model_path, device)

    windows = sliding_windows(iq, window=window, hop=hop)
    features = create_v3_features(windows)  # (N, 4, window)

    probs_batches = []
    with torch.no_grad():
        for start in range(0, len(features), BATCH_SIZE):
            batch = torch.from_numpy(features[start:start + BATCH_SIZE]).to(_device)
            logits = model(batch)
            probs_batches.append(torch.softmax(logits, dim=1).cpu().numpy())

    probs = np.concatenate(probs_batches, axis=0)      # (N, num_classes)
    mean_probs = probs.mean(axis=0)                     # (num_classes,)

    idx = int(np.argmax(mean_probs))
    predicted_class = _classes[idx]
    confidence = float(mean_probs[idx])
    level = confidence_level(confidence)

    probabilities = {name: float(mean_probs[i]) for i, name in enumerate(_classes)}

    return {
        "modulation": UNKNOWN_LABEL if level == "low" else predicted_class,
        "predicted_class": predicted_class,
        "confidence": confidence,
        "confidence_level": level,
        "probabilities": probabilities,
        "windows_analyzed": int(len(features)),
        "model": model_info(),
    }
