import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_
from app.database import get_db
from app.models import User, SyncWord
from app.schemas.sync_word import SyncWordCreate, SyncWordRead, SyncWordUpdate
from app.services.auth_service import get_current_user

router = APIRouter(prefix="/api/sync-words", tags=["sync_words"])


@router.get("", response_model=list[SyncWordRead])
async def list_sync_words(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return global sync words plus user's own."""
    result = await db.execute(
        select(SyncWord).where(
            or_(SyncWord.user_id == current_user.id, SyncWord.user_id.is_(None))
        )
    )
    return result.scalars().all()


@router.post("", response_model=SyncWordRead, status_code=status.HTTP_201_CREATED)
async def create_sync_word(
    payload: SyncWordCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    sw = SyncWord(
        user_id=current_user.id,
        name=payload.name,
        bit_pattern=payload.bit_pattern,
        description=payload.description,
    )
    db.add(sw)
    await db.flush()
    await db.refresh(sw)
    return sw


@router.patch("/{sw_id}", response_model=SyncWordRead)
async def update_sync_word(
    sw_id: uuid.UUID,
    payload: SyncWordUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(SyncWord).where(SyncWord.id == sw_id, SyncWord.user_id == current_user.id))
    sw = result.scalar_one_or_none()
    if not sw:
        raise HTTPException(status_code=404, detail="Sync word not found")
    for field, val in payload.model_dump(exclude_none=True).items():
        setattr(sw, field, val)
    await db.flush()
    await db.refresh(sw)
    return sw


@router.delete("/{sw_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_sync_word(
    sw_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(select(SyncWord).where(SyncWord.id == sw_id, SyncWord.user_id == current_user.id))
    sw = result.scalar_one_or_none()
    if not sw:
        raise HTTPException(status_code=404, detail="Sync word not found")
    await db.delete(sw)
