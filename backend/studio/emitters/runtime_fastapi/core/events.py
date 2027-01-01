"""Server-sent events: every write publishes the entity key so open browsers refresh live."""
import asyncio
import json

_queues: set = set()


def publish(entity: str) -> None:
    msg = f"data: {json.dumps({'entity': entity})}\n\n"
    for q in list(_queues):
        try:
            q.put_nowait(msg)
        except Exception:
            pass


async def stream(request):
    q: asyncio.Queue = asyncio.Queue(maxsize=200)
    _queues.add(q)
    try:
        yield ": connected\n\n"
        while True:
            if await request.is_disconnected():
                break
            try:
                yield await asyncio.wait_for(q.get(), timeout=15)
            except asyncio.TimeoutError:
                yield ": ping\n\n"
    finally:
        _queues.discard(q)
