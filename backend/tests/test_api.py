from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import admin, app, moderator


def test_session():
    content = {
        "R": [{"title": "Test", "q": ["?"] * 4, "opts": ["x"] * n} for n in (5, 5, 5, 4, 3)],
        "short": ["x"] * 20,
        "hints": ["x"] * 4,
        "seeds": ["тест"],
        "themes": ["x"] * 5,
        "empty": ["x"] * 5,
        "stories": [["x"] * n for n in (5, 5, 5, 4, 3) for _ in range(4)],
        "reflection": "?",
        "stem": "...",
    }
    with TestClient(app) as c:
        code = "test-" + uuid4().hex[:8]
        path = "/api/events/" + code
        root = "/api/admin"
        auth = {"Authorization": "Bearer " + admin}
        mod = {"Authorization": "Bearer " + moderator}
        assert c.get(root).status_code == 401
        assert c.post(root, json={"code": code}, headers=mod).status_code == 403
        assert c.post(root, json={"code": code, "content": content}, headers=auth).is_success
        assert c.get(root, headers=auth).json()["role"] == "admin"
        vote = {"token": uuid4().hex, "answers": [0] * 16, "phrase": "  ОБЩИЕ   дела "}
        for extra in [
            {"answers": [0] * 20},
            {"answers": [4] * 16},
            {"note": "private"},
            {"phrase": "<script>"},
        ]:
            assert c.post(path + "/vote", json=vote | extra).status_code == 422
        for i in range(10):
            assert c.get(path + "/stats").json()["rows"] is None
            vote["token"] = uuid4().hex
            for _ in range(2):
                assert c.post(path + "/vote", json=vote).is_success
        stats = c.get(path + "/stats").json()
        assert stats["n"] == 10 and not stats["tags"]
        assert all(r[0] == 10 for r in stats["rows"])
        url = root + "/" + code
        assert c.post(
            url + "/queue", headers=mod, json={"phrase": "общие дела", "approve": True}
        ).is_success
        assert c.get(path + "/stats").json()["tags"] == {"общие дела": 10}
        assert c.post(url, headers=auth, json={"state": "closed", "published": False}).is_success
        assert c.post(path + "/vote", json=vote).is_success
        assert c.post(path + "/vote", json=vote | {"token": uuid4().hex}).status_code == 409
        stats = c.get(path + "/stats").json()
        assert stats["rows"] is None and not stats["tags"]
