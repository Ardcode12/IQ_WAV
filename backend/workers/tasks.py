"""
Celery tasks for the IQ_Wave signal processing pipeline.
Each task:
  1. Updates Job status in PostgreSQL (sync connection)
  2. Runs the corresponding DSP stage
  3. Publishes progress to Redis → WebSocket
  4. Saves results to analysis_results table
"""
from __future__ import annotations

import json
import uuid
import traceback
from datetime import datetime, timezone

import redis
from celery import Task
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker, Session

from app.config import get_settings
from app.models import Job, JobStatus, JobStage, Project, DetectedParameters, AnalysisResult

settings = get_settings()

# ─── Sync SQLAlchemy (Celery workers are sync) ────────────────────────────────
sync_engine = create_engine(settings.database_sync_url, pool_pre_ping=True)
SyncSession = sessionmaker(bind=sync_engine, expire_on_commit=False)

# ─── Redis sync client for pub/sub publishing ─────────────────────────────────
redis_client = redis.from_url(settings.redis_url, decode_responses=True)

# ─── Import celery app ────────────────────────────────────────────────────────
from celery_app import celery_app


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _publish(job_id: str, payload: dict):
    """Best-effort progress publish — never fail a job because Redis is down."""
    try:
        redis_client.publish(f"job:{job_id}", json.dumps(payload))
    except Exception:
        pass


def _set_job_status(db: Session, job_id: str, status: JobStatus, progress: int = 0, error: str = None):
    job = db.get(Job, uuid.UUID(job_id))
    if not job:
        return
    job.status = status
    job.progress = progress
    if status == JobStatus.processing and not job.started_at:
        job.started_at = datetime.now(timezone.utc)
    if status in (JobStatus.complete, JobStatus.failed):
        job.finished_at = datetime.now(timezone.utc)
    if error:
        job.error_message = error
    db.commit()


def _save_result(db: Session, project_id: str, stage: str, result_data: dict, artifact_path: str = None):
    ar = AnalysisResult(
        project_id=uuid.UUID(project_id),
        stage=stage,
        result_data=result_data,
        artifact_path=artifact_path,
    )
    db.add(ar)
    db.commit()


def _get_project(db: Session, project_id: str) -> Project:
    return db.get(Project, uuid.UUID(project_id))


# ─────────────────────────────────────────────────────────────────────────────
# Task: Parameter Detection
# ─────────────────────────────────────────────────────────────────────────────

def run_detect_parameters(db: Session, project_id: str, job_id: str, publish=None):
    """
    Detection-stage core: load signal -> DSP parameter estimation ->
    V3 ML modulation classification -> persist.

    Shared by the Celery worker and the synchronous dev-mode endpoint.
    `publish(job_id, payload)` is optional so this works without Redis.
    """
    def _pub(payload: dict):
        if publish:
            try:
                publish(job_id, payload)
            except Exception:
                pass

    def progress_cb(pct, msg):
        _set_job_status(db, job_id, JobStatus.processing, pct)
        _pub({"type": "progress", "job_id": job_id, "progress": pct, "stage": "detect", "message": msg})

    _set_job_status(db, job_id, JobStatus.processing, 0)
    _pub({"type": "progress", "job_id": job_id, "progress": 0, "stage": "detect", "message": "Loading signal…"})

    project = _get_project(db, project_id)
    if not project:
        raise ValueError("Project not found")

    # Load signal
    from dsp.ingest import load_signal
    sig = load_signal(
        path=project.stored_filename,
        file_type=project.file_type,
        sample_rate_hint=project.known_sample_rate,
        center_freq_hint=project.known_center_freq or 0.0,
    )

    # Run parameter estimation (DSP)
    from dsp.parameter_estimation import estimate_parameters
    result = estimate_parameters(sig.iq, sig.sample_rate, progress_cb=progress_cb)

    # Run V3 ML modulation classification (primary classifier)
    progress_cb(72, "Classifying modulation (V3 CNN + SE)…")
    ml_result = _run_ml_classification(sig.iq)

    if ml_result and "error" not in ml_result:
        final_mod = ml_result["modulation"]
        final_conf = ml_result["confidence"]
        candidates = [
            {"name": name, "confidence": round(conf, 4)}
            for name, conf in sorted(
                ml_result["probabilities"].items(), key=lambda kv: kv[1], reverse=True
            )
        ]
    else:
        # Fall back to the DSP heuristic if ML is unavailable
        final_mod = result.modulation_type
        final_conf = result.modulation_confidence
        candidates = result.modulation_candidates

    # Save detected parameters
    existing = db.execute(
        select(DetectedParameters).where(DetectedParameters.project_id == uuid.UUID(project_id))
    ).scalar_one_or_none()

    if existing:
        dp = existing
    else:
        dp = DetectedParameters(project_id=uuid.UUID(project_id))
        db.add(dp)

    dp.sample_rate_estimate = result.sample_rate
    dp.modulation_type = final_mod
    dp.modulation_confidence = final_conf
    dp.modulation_candidates = json.dumps(candidates)
    dp.fec_type = result.fec_type
    dp.fec_confidence = result.fec_confidence
    dp.interleaving_type = result.interleaving_type
    dp.interleaving_confidence = result.interleaving_confidence
    dp.snr_db = result.snr_db
    dp.center_freq_estimate = result.center_freq_offset
    dp.signal_bandwidth = result.signal_bandwidth
    dp.symbol_rate = result.symbol_rate
    db.commit()

    # Save spectrogram + PSD + ML result
    result_data = {
        "sample_rate": result.sample_rate,
        "snr_db": result.snr_db,
        "signal_bandwidth": result.signal_bandwidth,
        "symbol_rate": result.symbol_rate,
        "center_freq_offset": result.center_freq_offset,
        "modulation_type": final_mod,
        "modulation_confidence": final_conf,
        "modulation_candidates": candidates,
        "fec_type": result.fec_type,
        "fec_confidence": result.fec_confidence,
        "interleaving_type": result.interleaving_type,
        "interleaving_confidence": result.interleaving_confidence,
        "psd_freqs": result.psd_freqs,
        "psd_powers": result.psd_powers,
        "spectrogram_times": result.spectrogram_times,
        "spectrogram_freqs": result.spectrogram_freqs,
        "spectrogram_matrix": result.spectrogram_matrix,
        "ml": ml_result,
        "heuristic": {
            "modulation_type": result.modulation_type,
            "modulation_confidence": result.modulation_confidence,
            "modulation_candidates": result.modulation_candidates,
        },
    }
    _save_result(db, project_id, "detect", result_data)

    _set_job_status(db, job_id, JobStatus.complete, 100)
    _pub({
        "type": "complete",
        "job_id": job_id,
        "status": "complete",
        "progress": 100,
        "stage": "detect",
        "result": {
            "modulation_type": final_mod,
            "modulation_confidence": final_conf,
            "snr_db": result.snr_db,
            "signal_bandwidth": result.signal_bandwidth,
            "symbol_rate": result.symbol_rate,
            "ml": ml_result,
        },
    })


def _run_ml_classification(iq):
    """Run V3 inference; return a dict (possibly with 'error'), never raises."""
    if not settings.ml_enabled:
        return {"error": "ml_disabled"}
    try:
        from ml.inference import predict_modulation
        return predict_modulation(
            iq,
            model_path=settings.ml_model_path,
            device=settings.ml_device,
            window=settings.ml_window,
            hop=settings.ml_hop,
        )
    except Exception as e:  # model missing / torch error -> heuristic fallback
        return {"error": f"{type(e).__name__}: {e}"}


@celery_app.task(name="tasks.detect_parameters", bind=True)
def task_detect_parameters(self, project_id: str, job_id: str):
    with SyncSession() as db:
        try:
            run_detect_parameters(db, project_id, job_id, publish=_publish)
        except Exception as e:
            err_msg = f"{type(e).__name__}: {e}\n{traceback.format_exc()}"
            _set_job_status(db, job_id, JobStatus.failed, 0, error=err_msg)
            _publish(job_id, {"type": "error", "job_id": job_id, "status": "failed", "message": str(e)})
            raise


# ─────────────────────────────────────────────────────────────────────────────
# FEC / interleaving identification core (candidate testing, post-demod)
# ─────────────────────────────────────────────────────────────────────────────

def run_identify(db: Session, project_id: str, job_id: str, params: dict | None = None, publish=None):
    params = params or {}

    def _pub(payload: dict):
        if publish:
            try:
                publish(job_id, payload)
            except Exception:
                pass

    def progress_cb(pct, msg):
        _set_job_status(db, job_id, JobStatus.processing, pct)
        _pub({"type": "progress", "job_id": job_id, "progress": pct, "stage": "identify", "message": msg})

    _set_job_status(db, job_id, JobStatus.processing, 0)
    _pub({"type": "progress", "job_id": job_id, "progress": 0, "stage": "identify", "message": "Loading demodulated bits…"})

    import numpy as np
    ar = db.execute(
        select(AnalysisResult).where(
            AnalysisResult.project_id == uuid.UUID(project_id),
            AnalysisResult.stage == "demod",
        ).order_by(AnalysisResult.created_at.desc()).limit(1)
    ).scalar_one_or_none()

    if not ar or not ar.result_data or "bits" not in ar.result_data:
        raise ValueError("No demodulated bits found. Run demodulation first.")

    bits = np.array([int(b) for b in ar.result_data["bits"]], dtype=np.int8)

    progress_cb(25, "Testing FEC / interleaving candidates…")
    from dsp.signal_id import identify_fec_and_interleaving
    result = identify_fec_and_interleaving(
        bits,
        max_interleave_candidates=params.get("max_candidates") or 64,
    )

    progress_cb(85, "Saving identification…")
    dp = db.execute(
        select(DetectedParameters).where(DetectedParameters.project_id == uuid.UUID(project_id))
    ).scalar_one_or_none()
    if dp is None:
        dp = DetectedParameters(project_id=uuid.UUID(project_id))
        db.add(dp)
    dp.fec_type = result["fec"]["type"]
    dp.fec_confidence = result["fec"]["confidence"]
    dp.interleaving_type = result["interleaving"]["type"]
    dp.interleaving_confidence = result["interleaving"]["confidence"]
    db.commit()

    _save_result(db, project_id, "identify", result)

    _set_job_status(db, job_id, JobStatus.complete, 100)
    _pub({
        "type": "complete",
        "job_id": job_id,
        "status": "complete",
        "progress": 100,
        "stage": "identify",
        "result": {
            "fec": result["fec"],
            "interleaving": result["interleaving"],
            "payload": result["payload"],
        },
    })


@celery_app.task(name="tasks.identify", bind=True)
def task_identify(self, project_id: str, job_id: str, params: dict):
    with SyncSession() as db:
        try:
            run_identify(db, project_id, job_id, params, publish=_publish)
        except Exception as e:
            _set_job_status(db, job_id, JobStatus.failed, 0, error=traceback.format_exc())
            _publish(job_id, {"type": "error", "job_id": job_id, "status": "failed", "message": str(e)})
            raise


# ─────────────────────────────────────────────────────────────────────────────
# Demodulation core (shared by Celery worker and synchronous dev mode)
# ─────────────────────────────────────────────────────────────────────────────

def run_demodulate(db: Session, project_id: str, job_id: str, params: dict, publish=None):
    def _pub(payload: dict):
        if publish:
            try:
                publish(job_id, payload)
            except Exception:
                pass

    def progress_cb(pct, msg):
        _set_job_status(db, job_id, JobStatus.processing, pct)
        _pub({"type": "progress", "job_id": job_id, "progress": pct, "stage": "demod", "message": msg})

    _set_job_status(db, job_id, JobStatus.processing, 0)
    _pub({"type": "progress", "job_id": job_id, "progress": 0, "stage": "demod", "message": "Loading signal…"})

    project = _get_project(db, project_id)

    from dsp.ingest import load_signal
    sig = load_signal(
        path=project.stored_filename,
        file_type=project.file_type,
        sample_rate_hint=project.known_sample_rate,
    )

    from dsp.demodulators import demodulate
    dp_result = db.execute(
        select(DetectedParameters).where(DetectedParameters.project_id == uuid.UUID(project_id))
    ).scalar_one_or_none()

    sym_rate = params.get("symbol_rate") or (dp_result.symbol_rate if dp_result else sig.sample_rate / 8)

    result = demodulate(
        iq=sig.iq,
        modulation=params["modulation_type"],
        sample_rate=sig.sample_rate,
        symbol_rate=sym_rate,
        carrier_freq=params.get("carrier_freq", 0.0),
        deviation=params.get("deviation", 0.0),
        progress_cb=progress_cb,
    )

    # Save constellation and bits
    constellation_data = [{"i": c.real, "q": c.imag} for c in result.constellation[:4096]]
    bits_str = "".join(str(b) for b in result.hard_bits[:100000])

    result_data = {
        "modulation": result.modulation,
        "bit_count": result.bit_count,
        "symbol_count": result.symbol_count,
        "evm_rms": result.evm_rms,
        "bits": bits_str,
        "constellation": constellation_data,
    }
    _save_result(db, project_id, "demod", result_data)

    _set_job_status(db, job_id, JobStatus.complete, 100)
    _pub({
        "type": "complete",
        "job_id": job_id,
        "status": "complete",
        "progress": 100,
        "stage": "demod",
        "result": {
            "modulation": result.modulation,
            "bit_count": result.bit_count,
            "evm_rms": result.evm_rms,
            "constellation": constellation_data[:256],
        },
    })


@celery_app.task(name="tasks.demodulate", bind=True)
def task_demodulate(self, project_id: str, job_id: str, params: dict):
    with SyncSession() as db:
        try:
            run_demodulate(db, project_id, job_id, params, publish=_publish)
        except Exception as e:
            _set_job_status(db, job_id, JobStatus.failed, 0, error=traceback.format_exc())
            _publish(job_id, {"type": "error", "job_id": job_id, "status": "failed", "message": str(e)})
            raise


# ─────────────────────────────────────────────────────────────────────────────
# De-interleave core (shared by Celery worker and synchronous dev mode)
# ─────────────────────────────────────────────────────────────────────────────

def run_deinterleave(db: Session, project_id: str, job_id: str, params: dict, publish=None):
    def _pub(payload: dict):
        if publish:
            try:
                publish(job_id, payload)
            except Exception:
                pass

    def progress_cb(pct, msg):
        _set_job_status(db, job_id, JobStatus.processing, pct)
        _pub({"type": "progress", "job_id": job_id, "progress": pct, "stage": "deinterleave", "message": msg})

    _set_job_status(db, job_id, JobStatus.processing, 0)
    _pub({"type": "progress", "job_id": job_id, "progress": 0, "stage": "deinterleave", "message": "Loading demod bits…"})

    # Get demod bits
    import numpy as np
    ar = db.execute(
        select(AnalysisResult).where(
            AnalysisResult.project_id == uuid.UUID(project_id),
            AnalysisResult.stage == "demod",
        ).order_by(AnalysisResult.created_at.desc()).limit(1)
    ).scalar_one_or_none()

    if not ar or not ar.result_data or "bits" not in ar.result_data:
        raise ValueError("No demodulated bits found. Run demodulation first.")

    bits = np.array([int(b) for b in ar.result_data["bits"]], dtype=np.int8)

    from dsp.deinterleavers import deinterleave
    result = deinterleave(
        bits=bits,
        scheme=params.get("scheme", "block"),
        rows=params.get("rows", 8),
        cols=params.get("cols", 8),
        depth=params.get("depth", 5),
        period=params.get("period"),
        seed=params.get("seed", 42),
        length=params.get("length"),
        progress_cb=progress_cb,
    )

    bits_str = "".join(str(b) for b in result.output_bits[:100000])
    result_data = {
        "scheme": result.scheme,
        "input_length": result.input_length,
        "output_length": result.output_length,
        "bits": bits_str,
        "params": result.params,
    }
    _save_result(db, project_id, "deinterleave", result_data)

    _set_job_status(db, job_id, JobStatus.complete, 100)
    _pub({
        "type": "complete",
        "job_id": job_id,
        "status": "complete",
        "progress": 100,
        "stage": "deinterleave",
        "result": {"scheme": result.scheme, "output_length": result.output_length},
    })


@celery_app.task(name="tasks.deinterleave", bind=True)
def task_deinterleave(self, project_id: str, job_id: str, params: dict):
    with SyncSession() as db:
        try:
            run_deinterleave(db, project_id, job_id, params, publish=_publish)
        except Exception as e:
            _set_job_status(db, job_id, JobStatus.failed, 0, error=traceback.format_exc())
            _publish(job_id, {"type": "error", "job_id": job_id, "status": "failed", "message": str(e)})
            raise


# ─────────────────────────────────────────────────────────────────────────────
# FEC decode core (shared by Celery worker and synchronous dev mode)
# ─────────────────────────────────────────────────────────────────────────────

def run_fec_decode(db: Session, project_id: str, job_id: str, params: dict, publish=None):
    def _pub(payload: dict):
        if publish:
            try:
                publish(job_id, payload)
            except Exception:
                pass

    def progress_cb(pct, msg):
        _set_job_status(db, job_id, JobStatus.processing, pct)
        _pub({"type": "progress", "job_id": job_id, "progress": pct, "stage": "fec", "message": msg})

    _set_job_status(db, job_id, JobStatus.processing, 0)
    _pub({"type": "progress", "job_id": job_id, "progress": 0, "stage": "fec", "message": "Loading bits…"})

    import numpy as np
    # Get bits from most recent de-interleave or demod
    ar = db.execute(
        select(AnalysisResult).where(
            AnalysisResult.project_id == uuid.UUID(project_id),
            AnalysisResult.stage.in_(["deinterleave", "demod"]),
        ).order_by(AnalysisResult.created_at.desc()).limit(1)
    ).scalar_one_or_none()

    if not ar or not ar.result_data or "bits" not in ar.result_data:
        raise ValueError("No bits found. Run demodulation first.")

    bits = np.array([int(b) for b in ar.result_data["bits"]], dtype=np.int8)

    from dsp.fec import fec_decode
    result = fec_decode(
        bits=bits,
        scheme=params.get("scheme", "viterbi"),
        constraint_length=params.get("constraint_length", 7),
        polynomials=params.get("polynomials"),
        rs_n=params.get("rs_n", 255),
        rs_k=params.get("rs_k", 223),
        progress_cb=progress_cb,
    )

    bits_str = "".join(str(b) for b in result.decoded_bits[:100000])
    result_data = {
        "scheme": result.scheme,
        "input_bit_count": result.input_bit_count,
        "output_bit_count": result.output_bit_count,
        "bit_error_rate": result.bit_error_rate,
        "corrections_made": result.corrections_made,
        "decode_success": result.decode_success,
        "notes": result.notes,
        "bits": bits_str,
    }
    _save_result(db, project_id, "fec", result_data)

    _set_job_status(db, job_id, JobStatus.complete, 100)
    _pub({
        "type": "complete",
        "job_id": job_id,
        "status": "complete",
        "progress": 100,
        "stage": "fec",
        "result": {
            "scheme": result.scheme,
            "decode_success": result.decode_success,
            "bit_error_rate": result.bit_error_rate,
            "corrections_made": result.corrections_made,
            "notes": result.notes,
        },
    })


@celery_app.task(name="tasks.fec_decode", bind=True)
def task_fec_decode(self, project_id: str, job_id: str, params: dict):
    with SyncSession() as db:
        try:
            run_fec_decode(db, project_id, job_id, params, publish=_publish)
        except Exception as e:
            _set_job_status(db, job_id, JobStatus.failed, 0, error=traceback.format_exc())
            _publish(job_id, {"type": "error", "job_id": job_id, "status": "failed", "message": str(e)})
            raise


# ─────────────────────────────────────────────────────────────────────────────
# Correlation core (shared by Celery worker and synchronous dev mode)
# ─────────────────────────────────────────────────────────────────────────────

def run_correlate(db: Session, project_id: str, job_id: str, params: dict, publish=None):
    def _pub(payload: dict):
        if publish:
            try:
                publish(job_id, payload)
            except Exception:
                pass

    def progress_cb(pct, msg):
        _set_job_status(db, job_id, JobStatus.processing, pct)
        _pub({"type": "progress", "job_id": job_id, "progress": pct, "stage": "correlate", "message": msg})

    _set_job_status(db, job_id, JobStatus.processing, 0)
    _pub({"type": "progress", "job_id": job_id, "progress": 0, "stage": "correlate", "message": "Loading bits…"})

    import numpy as np
    from app.models import SyncWord

    # Get decoded bits
    ar = db.execute(
        select(AnalysisResult).where(
            AnalysisResult.project_id == uuid.UUID(project_id),
            AnalysisResult.stage.in_(["fec", "deinterleave", "demod"]),
        ).order_by(AnalysisResult.created_at.desc()).limit(1)
    ).scalar_one_or_none()

    if not ar or not ar.result_data or "bits" not in ar.result_data:
        raise ValueError("No decoded bits found.")

    bits = np.array([int(b) for b in ar.result_data["bits"]], dtype=np.int8)

    # Build sync word list
    sync_words = []
    sw_ids = params.get("sync_word_ids", [])
    if sw_ids:
        db_sws = db.execute(
            select(SyncWord).where(SyncWord.id.in_([uuid.UUID(i) for i in sw_ids]))
        ).scalars().all()
        sync_words.extend([{"name": sw.name, "bit_pattern": sw.bit_pattern} for sw in db_sws])

    for pat in (params.get("custom_patterns") or []):
        sync_words.append({"name": f"custom_{pat[:8]}", "bit_pattern": pat})

    if not sync_words:
        raise ValueError("No sync words provided.")

    from dsp.correlator import correlate_sync_words
    result = correlate_sync_words(
        bits=bits,
        sync_words=sync_words,
        threshold=params.get("threshold", 0.8),
        progress_cb=progress_cb,
    )

    result_data = {
        "total_bits": result.total_bits,
        "peaks": [
            {
                "position": p.position,
                "sync_word_name": p.sync_word_name,
                "confidence": p.confidence,
                "hamming_distance": p.hamming_distance,
            }
            for p in result.peaks
        ],
        "annotated_segments": result.annotated_segments,
    }
    _save_result(db, project_id, "correlate", result_data)

    _set_job_status(db, job_id, JobStatus.complete, 100)
    _pub({
        "type": "complete",
        "job_id": job_id,
        "status": "complete",
        "progress": 100,
        "stage": "correlate",
        "result": {
            "total_bits": result.total_bits,
            "peaks_found": len(result.peaks),
            "segments": len(result.annotated_segments),
        },
    })


@celery_app.task(name="tasks.correlate", bind=True)
def task_correlate(self, project_id: str, job_id: str, params: dict):
    with SyncSession() as db:
        try:
            run_correlate(db, project_id, job_id, params, publish=_publish)
        except Exception as e:
            _set_job_status(db, job_id, JobStatus.failed, 0, error=traceback.format_exc())
            _publish(job_id, {"type": "error", "job_id": job_id, "status": "failed", "message": str(e)})
            raise
