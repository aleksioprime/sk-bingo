"""Refuse a deployment during play or when the full session list is unavailable."""

import os
import sys

import httpx


def check(base):
    if not base.startswith(("https://", "http://127.0.0.1:", "http://localhost:")):
        raise ValueError("Для удалённого сервера нужен HTTPS")
    with httpx.Client(base_url=base, trust_env=False, timeout=15) as api:
        api.post(
            "/api/login",
            json={"login": os.getenv("BINGO_LOGIN", "admin"), "password": os.environ["ADMIN_KEY"]},
        ).raise_for_status()
        try:
            if not api.get("/api/me").raise_for_status().json()["is_admin"]:
                raise SystemExit("Для проверки всех сессий нужен администратор")
            events = api.get("/api/admin").raise_for_status().json()["events"]
            runs = [r for event in events for r in event["runs"]]
            active = sum(r["state"] == "open" for r in runs)
            print(f"Шаблонов {len(events)}, сессий {len(runs)}, открытых {active}")
            if active:
                raise SystemExit("Отложите деплой до завершения открытых сессий")
        finally:
            api.post("/api/logout", json={}).raise_for_status()


if __name__ == "__main__":
    check(sys.argv[1])
