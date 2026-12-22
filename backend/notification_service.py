import asyncio
import threading
from collections import deque


_listeners: set[asyncio.Queue] = set()
_listeners_lock = threading.Lock()
_recent_events: deque = deque(maxlen=100)


def publish_event(event_type: str, data: dict) -> None:
    event = {"type": event_type, "data": data}
    _recent_events.append(event)
    with _listeners_lock:
        listeners = list(_listeners)
    for listener in listeners:
        listener.put_nowait(event)


async def subscribe():
    queue = asyncio.Queue(maxsize=100)
    with _listeners_lock:
        _listeners.add(queue)
    try:
        for event in list(_recent_events)[-20:]:
            await queue.put(event)
        yield queue
    finally:
        with _listeners_lock:
            _listeners.discard(queue)
