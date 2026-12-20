import uuid
import json
import asyncio
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import AsyncSessionLocal
from app.models import Job
from app.services.redis_service import get_redis

router = APIRouter(tags=["websocket"])


@router.websocket("/ws/jobs/{job_id}")
async def websocket_job(websocket: WebSocket, job_id: str):
    await websocket.accept()

    r = await get_redis()
    pubsub = r.pubsub()
    await pubsub.subscribe(f"job:{job_id}")

    try:
        # Send current job state immediately on connect
        async with AsyncSessionLocal() as db:
            result = await db.execute(select(Job).where(Job.id == uuid.UUID(job_id)))
            job = result.scalar_one_or_none()
            if job:
                await websocket.send_json({
                    "type": "status",
                    "job_id": job_id,
                    "status": job.status.value,
                    "progress": job.progress,
                    "stage": job.stage.value,
                })

        # Listen for Redis pub/sub messages
        while True:
            try:
                message = await asyncio.wait_for(pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0), timeout=2.0)
                if message and message["type"] == "message":
                    data = json.loads(message["data"])
                    await websocket.send_json(data)
                    # If job is terminal, close after sending final message
                    if data.get("status") in ("complete", "failed"):
                        break
                else:
                    # Send heartbeat ping to keep connection alive
                    await websocket.send_json({"type": "ping"})
                    await asyncio.sleep(0.5)
            except asyncio.TimeoutError:
                try:
                    await websocket.send_json({"type": "ping"})
                except Exception:
                    break

    except WebSocketDisconnect:
        pass
    except Exception as e:
        try:
            await websocket.send_json({"type": "error", "message": str(e)})
        except Exception:
            pass
    finally:
        await pubsub.unsubscribe(f"job:{job_id}")
        await pubsub.close()
        try:
            await websocket.close()
        except Exception:
            pass
