import asyncio

from fastapi import HTTPException

from app.live import invalidate, stream


def test_audience_shares_snapshot_until_invalidation_or_last_disconnect():
    async def exercise():
        calls = 0

        async def snapshot(code):
            nonlocal calls
            calls += 1
            if calls == 4:
                raise HTTPException(404)
            return {"n": calls}

        listeners = [stream("run", snapshot) for _ in range(200)]
        frames = await asyncio.gather(*(anext(s) for s in listeners))
        assert set(frames) == {'data: {"n": 1}\n\n'}
        await invalidate("run")
        fresh = stream("run", snapshot)
        assert await anext(fresh) == 'data: {"n": 2}\n\n'
        await fresh.aclose()
        for listener in listeners:
            await listener.aclose()
        reconnect = stream("run", snapshot)
        assert await anext(reconnect) == 'data: {"n": 3}\n\n'
        await reconnect.aclose()
        assert [f async for f in stream("run", snapshot)] == ["event: removed\ndata: {}\n\n"]

    asyncio.run(exercise())
