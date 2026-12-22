import asyncio
import json

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from auth.authentication import get_session
from notification_service import subscribe


router = APIRouter(prefix="/api/notifications", tags=["notifications"])


@router.get("/stream")
async def notification_stream(request: Request) -> StreamingResponse:
    get_session(request)

    async def event_source():
        subscription = subscribe()
        queue = await subscription.__anext__()
        try:
            yield "event: connected\ndata: {\"connected\":true}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15)
                    yield f"event: {event['type']}\ndata: {json.dumps(event['data'])}\n\n"
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            await subscription.aclose()

    return StreamingResponse(
        event_source(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
