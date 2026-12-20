import uuid
from datetime import datetime
from typing import Optional, Any
from pydantic import BaseModel


class DetectedParametersRead(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    sample_rate_estimate: Optional[float]
    modulation_type: Optional[str]
    modulation_confidence: Optional[float]
    modulation_candidates: Optional[str]
    fec_type: Optional[str]
    fec_confidence: Optional[float]
    interleaving_type: Optional[str]
    interleaving_confidence: Optional[float]
    snr_db: Optional[float]
    center_freq_estimate: Optional[float]
    signal_bandwidth: Optional[float]
    symbol_rate: Optional[float]
    updated_at: datetime

    model_config = {"from_attributes": True}


class AnalysisResultRead(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    stage: str
    result_data: Optional[dict]
    artifact_path: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class DemodRequest(BaseModel):
    modulation_type: str  # BPSK | QPSK | 8PSK | QAM16 | QAM64 | FSK2 | FSK4
    sample_rate: Optional[float] = None
    symbol_rate: Optional[float] = None
    carrier_freq: Optional[float] = None
    deviation: Optional[float] = None  # For FSK


class IdentifyRequest(BaseModel):
    max_candidates: Optional[int] = None  # bounded interleave-candidate search size


class DeinterleaveRequest(BaseModel):
    scheme: str  # block | convolutional | diagonal | pseudo_random
    rows: Optional[int] = None
    cols: Optional[int] = None
    depth: Optional[int] = None
    period: Optional[int] = None
    seed: Optional[int] = None
    length: Optional[int] = None


class FECDecodeRequest(BaseModel):
    scheme: str  # viterbi | reed_solomon | ldpc
    constraint_length: Optional[int] = None
    polynomials: Optional[list[int]] = None
    rs_n: Optional[int] = None
    rs_k: Optional[int] = None


class CorrelateRequest(BaseModel):
    sync_word_ids: Optional[list[str]] = None
    custom_patterns: Optional[list[str]] = None
    threshold: float = 0.8
