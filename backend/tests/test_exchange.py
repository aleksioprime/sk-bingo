import json
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.exchange import decode_event, export_event
from app.main import app

fixture = Path(__file__).resolve().parents[2] / "frontend/src/event-template.json"
preview = "/api/admin/json/preview"


def test_file_round_trip():
    original = fixture.read_bytes()
    content = decode_event(original)
    assert export_event(content) == json.loads(original)
    assert decode_event(b"\xef\xbb\xbf```json\n" + original + b"\n```") == content
    assert decode_event(content.model_dump_json().encode()) == content


@pytest.mark.parametrize(
    "data", [b"[]", b'{"version":3}', b'{"version":1,"version":1}', b"\xff", b"{"]
)
def test_bad_files(data):
    with pytest.raises(ValueError):
        decode_event(data)


def test_admin_exchange(login):
    with TestClient(app) as c:
        auth = login(c)
        mod = login(c, "moderator")
        data = json.loads(fixture.read_bytes())
        assert c.post(preview, json=data, headers=mod).status_code == 403
        assert c.post(preview, json=data | {"n": 1}, headers=auth).status_code == 422
        before = c.get("/api/admin", headers=auth).json()
        content = c.post(preview, json=data, headers=auth).raise_for_status().json()
        assert c.get("/api/admin", headers=auth).json() == before
        code = "json-" + uuid4().hex[:8]
        c.post(
            "/api/admin", json={"code": code, "content": content}, headers=auth
        ).raise_for_status()
        run = (
            c.post(f"/api/admin/{code}/runs", json={}, headers=auth)
            .raise_for_status()
            .json()["code"]
        )
        c.post(
            f"/api/events/{run}/vote",
            json={"token": uuid4().hex, "answers": [0, 1], "phrase": "личное мнение"},
        ).raise_for_status()
        url = f"/api/admin/{code}/export"
        assert c.get(url, headers=mod).status_code == 403
        assert c.get(url).status_code == 401
        result = c.get(url, headers=auth)
        assert result.json() == data
        assert "attachment" in result.headers["content-disposition"]
        data["rounds"][0]["questions"][0]["stories"].pop()
        error = c.post(preview, json=data, headers=auth)
        assert error.status_code == 422 and "Вопрос 1" in error.json()["detail"]
