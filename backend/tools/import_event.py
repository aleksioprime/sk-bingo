import os
import sys
from pathlib import Path

import httpx

base, code, filename = sys.argv[1:]
assert base.startswith(("https://", "http://127.0.0.1:"))
headers = {"Authorization": "Bearer " + os.environ["ADMIN_KEY"]}
check = httpx.post(
    base + "/api/admin/json/preview",
    content=Path(filename).read_bytes(),
    headers={**headers, "Content-Type": "application/json"},
    timeout=30,
)
if check.status_code == 422:
    raise SystemExit(check.json()["detail"])
check.raise_for_status()
result = httpx.post(
    base + "/api/admin",
    json={"code": code, "content": check.json()},
    headers=headers,
    timeout=30,
)
print(result.status_code, result.text[:100])
result.raise_for_status()
