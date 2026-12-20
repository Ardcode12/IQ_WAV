import uuid
import json
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from starlette.concurrency import run_in_threadpool
from app.database import get_db
from app.config import get_settings
from app.models import User, Project, Job, JobStage, JobStatus, DetectedParameters, AnalysisResult
from app.schemas.analysis import (
    DetectedParametersRead,
    AnalysisResultRead,
    DemodRequest,
    IdentifyRequest,
    DeinterleaveRequest,
    FECDecodeRequest,
    CorrelateRequest,
)
from app.schemas.job import JobRead
from app.services.auth_service import get_current_user

router = APIRouter(prefix="/api/projects", tags=["analysis"])


async def _get_owned_project(project_id: uuid.UUID, user_id: uuid.UUID, db: AsyncSession) -> Project:
    result = await db.execute(
        select(Project).where(Project.id == project_id, Project.user_id == user_id)
    )
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


async def _create_job(project_id: uuid.UUID, stage: JobStage, params: dict | None, db: AsyncSession) -> Job:
    job = Job(
        project_id=project_id,
        stage=stage,
        status=JobStatus.queued,
        progress=0,
        started_at=datetime.now(timezone.utc),
        params_snapshot=json.dumps(params) if params else None,
    )
    db.add(job)
    await db.flush()
    await db.refresh(job)
    return job


@router.post("/{project_id}/analyze", response_model=JobRead, status_code=status.HTTP_202_ACCEPTED)
async def start_analyze(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = await _get_owned_project(project_id, current_user.id, db)
    if not project.stored_filename or project.stored_filename == "pending_upload":
        raise HTTPException(status_code=400, detail="No file uploaded yet")

    job = await _create_job(project.id, JobStage.detect, None, db)
    await db.commit()

    # Synchronous dev mode: run detection inline (no Celery / Redis required)
    if get_settings().sync_analysis:
        def _run_sync():
            from workers.tasks import SyncSession, run_detect_parameters
            with SyncSession() as sdb:
                run_detect_parameters(sdb, str(project.id), str(job.id), publish=None)

        await run_in_threadpool(_run_sync)
        await db.refresh(job)
        return job

    # Dispatch Celery task
    from workers.tasks import task_detect_parameters
    celery_result = task_detect_parameters.delay(str(project.id), str(job.id))

    # Update job with celery task id
    job.celery_task_id = celery_result.id
    await db.commit()
    await db.refresh(job)
    return job


@router.get("/{project_id}/parameters", response_model=DetectedParametersRead | None)
async def get_detected_parameters(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await _get_owned_project(project_id, current_user.id, db)
    result = await db.execute(
        select(DetectedParameters).where(DetectedParameters.project_id == project_id)
    )
    return result.scalar_one_or_none()


@router.get("/{project_id}/spectrogram")
async def get_spectrogram(
    project_id: uuid.UUID,
    resolution: int = 512,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return pre-computed spectrogram data for display."""
    await _get_owned_project(project_id, current_user.id, db)
    result = await db.execute(
        select(AnalysisResult).where(
            AnalysisResult.project_id == project_id,
            AnalysisResult.stage == "detect",
        ).order_by(AnalysisResult.created_at.desc()).limit(1)
    )
    ar = result.scalar_one_or_none()
    if not ar or not ar.result_data:
        raise HTTPException(status_code=404, detail="Spectrogram not computed yet. Run /analyze first.")
    return ar.result_data


@router.post("/{project_id}/demodulate", response_model=JobRead, status_code=status.HTTP_202_ACCEPTED)
async def start_demodulate(
    project_id: uuid.UUID,
    payload: DemodRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = await _get_owned_project(project_id, current_user.id, db)
    job = await _create_job(project.id, JobStage.demod, payload.model_dump(), db)
    await db.commit()

    if get_settings().sync_analysis:
        def _run_sync():
            from workers.tasks import SyncSession, run_demodulate
            with SyncSession() as sdb:
                run_demodulate(sdb, str(project.id), str(job.id), payload.model_dump(), publish=None)
        await run_in_threadpool(_run_sync)
        await db.refresh(job)
        return job

    from workers.tasks import task_demodulate
    celery_result = task_demodulate.delay(str(project.id), str(job.id), payload.model_dump())
    job.celery_task_id = celery_result.id
    await db.commit()
    await db.refresh(job)
    return job


@router.post("/{project_id}/identify", response_model=JobRead, status_code=status.HTTP_202_ACCEPTED)
async def start_identify(
    project_id: uuid.UUID,
    payload: IdentifyRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = await _get_owned_project(project_id, current_user.id, db)
    job = await _create_job(project.id, JobStage.identify, payload.model_dump(), db)
    await db.commit()

    if get_settings().sync_analysis:
        def _run_sync():
            from workers.tasks import SyncSession, run_identify
            with SyncSession() as sdb:
                run_identify(sdb, str(project.id), str(job.id), payload.model_dump(), publish=None)
        await run_in_threadpool(_run_sync)
        await db.refresh(job)
        return job

    from workers.tasks import task_identify
    celery_result = task_identify.delay(str(project.id), str(job.id), payload.model_dump())
    job.celery_task_id = celery_result.id
    await db.commit()
    await db.refresh(job)
    return job


@router.post("/{project_id}/deinterleave", response_model=JobRead, status_code=status.HTTP_202_ACCEPTED)
async def start_deinterleave(
    project_id: uuid.UUID,
    payload: DeinterleaveRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = await _get_owned_project(project_id, current_user.id, db)
    job = await _create_job(project.id, JobStage.deinterleave, payload.model_dump(), db)
    await db.commit()

    if get_settings().sync_analysis:
        def _run_sync():
            from workers.tasks import SyncSession, run_deinterleave
            with SyncSession() as sdb:
                run_deinterleave(sdb, str(project.id), str(job.id), payload.model_dump(), publish=None)
        await run_in_threadpool(_run_sync)
        await db.refresh(job)
        return job

    from workers.tasks import task_deinterleave
    celery_result = task_deinterleave.delay(str(project.id), str(job.id), payload.model_dump())
    job.celery_task_id = celery_result.id
    await db.commit()
    await db.refresh(job)
    return job


@router.post("/{project_id}/fec-decode", response_model=JobRead, status_code=status.HTTP_202_ACCEPTED)
async def start_fec_decode(
    project_id: uuid.UUID,
    payload: FECDecodeRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = await _get_owned_project(project_id, current_user.id, db)
    job = await _create_job(project.id, JobStage.fec, payload.model_dump(), db)
    await db.commit()

    if get_settings().sync_analysis:
        def _run_sync():
            from workers.tasks import SyncSession, run_fec_decode
            with SyncSession() as sdb:
                run_fec_decode(sdb, str(project.id), str(job.id), payload.model_dump(), publish=None)
        await run_in_threadpool(_run_sync)
        await db.refresh(job)
        return job

    from workers.tasks import task_fec_decode
    celery_result = task_fec_decode.delay(str(project.id), str(job.id), payload.model_dump())
    job.celery_task_id = celery_result.id
    await db.commit()
    await db.refresh(job)
    return job


@router.post("/{project_id}/correlate", response_model=JobRead, status_code=status.HTTP_202_ACCEPTED)
async def start_correlate(
    project_id: uuid.UUID,
    payload: CorrelateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = await _get_owned_project(project_id, current_user.id, db)
    job = await _create_job(project.id, JobStage.correlate, payload.model_dump(), db)
    await db.commit()

    if get_settings().sync_analysis:
        def _run_sync():
            from workers.tasks import SyncSession, run_correlate
            with SyncSession() as sdb:
                run_correlate(sdb, str(project.id), str(job.id), payload.model_dump(), publish=None)
        await run_in_threadpool(_run_sync)
        await db.refresh(job)
        return job

    from workers.tasks import task_correlate
    celery_result = task_correlate.delay(str(project.id), str(job.id), payload.model_dump())
    job.celery_task_id = celery_result.id
    await db.commit()
    await db.refresh(job)
    return job


@router.get("/{project_id}/results", response_model=list[AnalysisResultRead])
async def get_results(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await _get_owned_project(project_id, current_user.id, db)
    result = await db.execute(
        select(AnalysisResult)
        .where(AnalysisResult.project_id == project_id)
        .order_by(AnalysisResult.created_at)
    )
    return result.scalars().all()
