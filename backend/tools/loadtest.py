"""Run only against a fresh, isolated rehearsal created by this script."""

import argparse
import asyncio
import json
import os
import ssl
import time
from uuid import uuid4

import httpx


async def main(base: str, users: int, temporary: str | None):
    template = temporary or "load-" + uuid4().hex[:10]
    if users < 10:
        raise ValueError("Для проверки статистики нужно минимум 10 участников")
    if not base.startswith(("https://", "http://127.0.0.1:", "http://localhost:")):
        raise ValueError("Для удалённого стенда нужен HTTPS")
    credentials = {"login": os.getenv("BINGO_LOGIN", "admin"), "password": os.environ["ADMIN_KEY"]}
    context = ssl.create_default_context()
    async with httpx.AsyncClient(
        base_url=base, timeout=30, trust_env=False, verify=context
    ) as client:
        (await client.post("/api/login", json=credentials)).raise_for_status()
        participants = [
            httpx.AsyncClient(base_url=base, timeout=30, trust_env=False, verify=context)
            for _ in range(users)
        ]

        async def history():
            events = (await client.get("/api/admin")).raise_for_status().json()["events"]
            return next(e for e in events if e["code"] == template)

        if temporary:
            before = await history()
            if before["state"] != "open" or any(run["state"] == "open" for run in before["runs"]):
                raise RuntimeError("Нужен доступный шаблон без открытых сессий")
        else:
            created_template = (
                (
                    await client.post(
                        "/api/admin/demo/copy", json={"code": template, "listed": False}
                    )
                )
                .raise_for_status()
                .json()
            )
            assert created_template["code"] == template
        created = (
            (
                await client.post(
                    "/api/admin/" + template + "/runs",
                    json={"expected_active": 0, "request_id": uuid4().hex},
                )
            )
            .raise_for_status()
            .json()
        )
        code = created["code"]
        print(template, code, users, flush=True)
        path = "/api/events/" + code

        async def batch(name, method, suffix, bodies=None, *, target=path):
            async def one(i):
                start = time.perf_counter()
                resp = await participants[i].request(
                    method, target + suffix, json=bodies[i] if bodies else None
                )
                resp.raise_for_status()
                if suffix == "/vote":
                    assert resp.json()["accepted"]
                return (time.perf_counter() - start) * 1000, resp.json()

            results = await asyncio.gather(*(one(i) for i in range(users)))
            times = sorted(r[0] for r in results)
            print(
                f"{name} p50={times[users // 2]:.0f} p95={times[int(users * 0.95) - 1]:.0f} max={times[-1]:.0f} ms",
                flush=True,
            )
            return [r[1] for r in results]

        streams = []
        verified = False
        ended = False
        try:
            assert (await participants[0].get("/api/events")).status_code == 401
            events = (await client.get("/api/events")).raise_for_status().json()
            if not temporary:
                assert all(event["code"] != template for event in events)
            elif not before["published"]:
                (
                    await client.post("/api/runs/" + code, json={"published": True})
                ).raise_for_status()
            codes = await batch(
                "join",
                "POST",
                "",
                [{"join_code": created["join_code"]}] * users,
                target="/api/join",
            )
            assert all(item == {"code": code} for item in codes)
            content = (await batch("open", "GET", ""))[0]
            counts = [
                [0] * len(group or r["opts"])
                for r in content["R"]
                if not r["bonus"]
                for group in r["custom"]
            ]
            pending = next(
                t
                for i in range(51)
                if (t := "тест " + chr(1072 + i // 32) + chr(1072 + i % 32)) not in content["seeds"]
            )
            votes = []
            for i in range(users):
                answers = []
                for j, options in enumerate(counts):
                    k = (i + j) % len(options)
                    answers.append(k)
                    options[k] += 1
                votes.append(
                    {
                        "token": uuid4().hex,
                        "revision": content["revision"],
                        "answers": answers,
                        "phrase": content["seeds"][0] if i % 2 else pending,
                    }
                )
            ready = [asyncio.Event() for _ in participants]
            complete = [asyncio.Event() for _ in participants]
            first_frames = []
            final_frames = []

            async def listen(i):
                async with participants[i].stream("GET", path + "/stream") as response:
                    response.raise_for_status()
                    assert response.headers["content-type"].startswith("text/event-stream")
                    async for line in response.aiter_lines():
                        if not line.startswith("data: "):
                            continue
                        value = json.loads(line[6:])
                        if "n" not in value:
                            continue
                        if not ready[i].is_set():
                            assert value["n"] == 0 and value["rows"] is None
                            first_frames.append(time.perf_counter())
                            ready[i].set()
                        if value["state"] == "closed":
                            assert (
                                value["n"] == users
                                and not value["published"]
                                and not value["tags"]
                                and value["rows"] is None
                            )
                            return
                        if value["n"] == users and not complete[i].is_set():
                            assert value["rows"] == counts and value["tags"] == {
                                content["seeds"][0]: users // 2
                            }
                            final_frames.append(time.perf_counter())
                            complete[i].set()
                    raise RuntimeError("SSE stream interrupted")

            async def wait_for_all(flags):
                async with asyncio.timeout(45):
                    while not all(flag.is_set() for flag in flags):
                        for task in streams:
                            if task.done():
                                task.result()
                                raise RuntimeError("SSE ended early")
                        await asyncio.sleep(0.025)

            started = time.perf_counter()
            streams = [asyncio.create_task(listen(i)) for i in range(users)]
            await wait_for_all(ready)
            print(
                f"SSE ready {len(first_frames)} max={(max(first_frames) - started) * 1000:.0f} ms",
                flush=True,
            )
            sent = time.perf_counter()
            await batch("submit", "POST", "/vote", votes)
            await batch("retry", "POST", "/vote", votes)
            for result in await batch("stats", "GET", "/stats"):
                assert result["rows"] == counts and result["n"] == users
                assert result["tags"] == {content["seeds"][0]: users // 2}
            queue = (await client.get("/api/admin/" + code + "/queue")).raise_for_status().json()
            assert queue == [{"phrase": pending, "amount": users - users // 2}]
            await wait_for_all(complete)
            verified = True
            print(
                f"SSE final {len(final_frames)} max={(max(final_frames) - sent) * 1000:.0f} ms since submit start",
                flush=True,
            )
            print("All counts and moderation verified", flush=True)
            (
                await client.post("/api/runs/" + code, json={"end": True, "published": False})
            ).raise_for_status()
            ended = True
            await asyncio.wait_for(asyncio.gather(*streams), 30)
            print(f"SSE closed {users}", flush=True)
        finally:
            for task in streams:
                task.cancel()
            await asyncio.gather(*streams, return_exceptions=True)
            await asyncio.gather(*(p.aclose() for p in participants))
            if not ended:
                (
                    await client.post("/api/runs/" + code, json={"end": True, "published": False})
                ).raise_for_status()
            if temporary:
                current = (await client.get(path + "/stats")).raise_for_status().json()
                if current["n"] == 0 or (verified and current["n"] == users):
                    (
                        await client.post(
                            "/api/runs/" + code + "/delete",
                            json={
                                "confirm_join_code": created["join_code"],
                                "expected_n": current["n"],
                            },
                        )
                    ).raise_for_status()
                    assert (await client.get(path)).status_code == 404
                    assert (await history())["runs"] == before["runs"]
                    print("Test session deleted, history unchanged")
                else:
                    print("Unverified totals, retained closed run", code)
            else:
                (
                    await client.post(
                        "/api/admin/" + template, json={"state": "archived", "published": False}
                    )
                ).raise_for_status()
            (await client.post("/api/logout", json={})).raise_for_status()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("base")
    parser.add_argument("users", type=int, nargs="?", default=200)
    parser.add_argument(
        "--temporary",
        nargs="?",
        const="demo",
        metavar="TEMPLATE",
        help="Run on an existing template and remove the verified test session",
    )
    args = parser.parse_args()
    asyncio.run(main(args.base, args.users, args.temporary))
