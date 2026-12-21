import os
import sys
from pathlib import Path

import httpx

base, code, filename = sys.argv[1:]
assert base.startswith(("https://", "http://127.0.0.1:"))
client = httpx.Client(base_url=base, trust_env=False)
client.post(
    "/api/login",
    json={"login": os.getenv("BINGO_LOGIN", "admin"), "password": os.environ["ADMIN_KEY"]},
).raise_for_status()
try:
    check = client.post(
        base + "/api/admin/json/preview",
        content=Path(filename).read_bytes(),
        headers={"Content-Type": "application/json"},
        timeout=30,
    )
    if check.status_code == 422:
        raise SystemExit(check.json()["detail"])
    check.raise_for_status()
    result = client.post(
        base + "/api/admin",
        json={"code": code, "content": check.json()},
        timeout=30,
    )
    print(result.status_code, result.text[:100])
    result.raise_for_status()
finally:
    client.post("/api/logout", json={})
    client.close()
