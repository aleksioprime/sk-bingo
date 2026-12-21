import json
import os
import sys
from pathlib import Path

import httpx

base, code, filename = sys.argv[1:]
assert base.startswith(("https://", "http://127.0.0.1:"))
result = httpx.post(
    base + "/api/admin",
    json={"code": code, "content": json.loads(Path(filename).read_text())},
    headers={"Authorization": "Bearer " + os.environ["ADMIN_KEY"]},
    timeout=30,
)
print(result.status_code, result.text[:100])
result.raise_for_status()
