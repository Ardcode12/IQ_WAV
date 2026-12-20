import uuid
import os
import aiofiles
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from sqlalchemy.orm import selectinload
from app.database import get_db
from app.models import User, Project, Job, DetectedParameters
from app.schemas.project import ProjectCreate, ProjectRead, ProjectSummary
from app.services.auth_service import get_current_user
from app.config import get_settings

settings = get_settings()
router = APIRouter(prefix="/api/projects", tags=["projects"])

ALLOWED_EXTENSIONS = {".wav", ".iq", ".sigmf-data", ".bin", ".raw", ".complex"}
CHUNK_SIZE = 1024 * 1024  # 1 MB chunks


@router.get("", response_model=list[ProjectSummary])
async def list_projects(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Project)
        .where(Project.user_id == current_user.id)
        .options(
            selectinload(Project.jobs),
            selectinload(Project.detected_parameters),
        )
        .order_by(desc(Project.created_at))
    )
    projects = result.scalars().all()

    summaries = []
    for p in projects:
        latest_job = max(p.jobs, key=lambda j: j.created_at, default=None) if p.jobs else None
        summaries.append(ProjectSummary(
            id=p.id,
            name=p.name,
            source_filename=p.source_filename,
            file_type=p.file_type,
            file_size_bytes=p.file_size_bytes,
            known_center_freq=p.known_center_freq,
            known_sample_rate=p.known_sample_rate,
            created_at=p.created_at,
            latest_job_status=latest_job.status.value if latest_job else None,
            detected_modulation=p.detected_parameters.modulation_type if p.detected_parameters else None,
        ))
    return summaries


@router.post("", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
async def create_project(
    payload: ProjectCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = Project(
        user_id=current_user.id,
        name=payload.name,
        source_filename="pending_upload",
        stored_filename="pending_upload",
        file_type="unknown",
        known_center_freq=payload.known_center_freq,
        known_sample_rate=payload.known_sample_rate,
        notes=payload.notes,
    )
    db.add(project)
    await db.flush()
    await db.refresh(project)
    return project


@router.get("/{project_id}", response_model=ProjectRead)
async def get_project(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = await _get_owned_project(project_id, current_user.id, db)
    return project


@router.post("/{project_id}/upload", response_model=ProjectRead)
async def upload_file(
    project_id: uuid.UUID,
    file: UploadFile = File(...),
    name: str = Form(None),
    known_center_freq: float = Form(None),
    known_sample_rate: float = Form(None),
    notes: str = Form(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = await _get_owned_project(project_id, current_user.id, db)

    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported file type '{ext}'")

    upload_dir = Path(settings.upload_dir) / str(current_user.id)
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{project_id}{ext}"
    stored_path = upload_dir / stored_name

    total_bytes = 0
    async with aiofiles.open(stored_path, "wb") as out_file:
        while chunk := await file.read(CHUNK_SIZE):
            await out_file.write(chunk)
            total_bytes += len(chunk)

    file_type = "wav" if ext == ".wav" else "iq"
    project.source_filename = file.filename
    project.stored_filename = str(stored_path)
    project.file_type = file_type
    project.file_size_bytes = total_bytes
    if name:
        project.name = name
    if known_center_freq is not None:
        project.known_center_freq = known_center_freq
    if known_sample_rate is not None:
        project.known_sample_rate = known_sample_rate
    if notes:
        project.notes = notes

    await db.flush()
    await db.refresh(project)
    return project


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = await _get_owned_project(project_id, current_user.id, db)
    # Remove stored file
    if project.stored_filename and os.path.exists(project.stored_filename):
        os.remove(project.stored_filename)
    await db.delete(project)


async def _get_owned_project(project_id: uuid.UUID, user_id: uuid.UUID, db: AsyncSession) -> Project:
    result = await db.execute(
        select(Project).where(Project.id == project_id, Project.user_id == user_id)
    )
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project
