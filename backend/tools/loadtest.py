"""Run only against a fresh, isolated rehearsal created by this script."""

import asyncio
import os
import ssl
import sys
import time
from uuid import uuid4

import httpx


async def main(base: str, users: int):
    template = "load-" + uuid4().hex[:10]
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
        created_template = (
            (await client.post("/api/admin", json={"code": template, "listed": False}))
            .raise_for_status()
            .json()
        )
        assert created_template["code"] == template
        created = (
            (await client.post("/api/admin/" + template + "/runs", json={}))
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

        try:
            assert (await participants[0].get("/api/events")).status_code == 401
            events = (await client.get("/api/events")).raise_for_status().json()
            assert all(event["code"] != template for event in events)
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
                        "answers": answers,
                        "phrase": content["seeds"][0] if i % 2 else pending,
                    }
                )
            await batch("submit", "POST", "/vote", votes)
            await batch("retry", "POST", "/vote", votes)
            for result in await batch("stats", "GET", "/stats"):
                assert result["rows"] == counts and result["n"] == users
                assert result["tags"] == {content["seeds"][0]: users // 2}
            queue = (await client.get("/api/admin/" + code + "/queue")).raise_for_status().json()
            assert queue == [{"phrase": pending, "amount": users - users // 2}]
            print("All counts and moderation verified")
        finally:
            await asyncio.gather(*(p.aclose() for p in participants))
            (
                await client.post("/api/runs/" + code, json={"end": True, "published": False})
            ).raise_for_status()
            (
                await client.post(
                    "/api/admin/" + template,
                    json={"state": "archived", "published": False},
                )
            ).raise_for_status()
            (await client.post("/api/logout", json={})).raise_for_status()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 200))
