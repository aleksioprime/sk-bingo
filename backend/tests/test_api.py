from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app


def sample_content():
    return {
        "R": [
            {"title": "Test", "q": ["?"] * 4, "opts": [str(i) for i in range(n)]}
            for n in (5, 5, 5, 4, 3)
        ],
        "short": ["x"] * 20,
        "hints": ["x"] * 4,
        "seeds": ["тест"],
        "themes": ["x"] * 5,
        "empty": ["x"] * 5,
        "stories": [["x"] * n for n in (5, 5, 5, 4, 3) for _ in range(4)],
        "reflection": "?",
        "stem": "...",
    }


def test_session(login):
    content = sample_content()
    with TestClient(app) as c:
        auth = login(c)
        mod = login(c, "moderator")
        code = "test-" + uuid4().hex[:8]
        path = "/api/events/" + code
        root = "/api/admin"
        assert c.get(root).status_code == 401
        assert c.post(root, json={"code": code}, headers=mod).status_code == 403
        assert c.post(root, json={"code": code, "content": content}, headers=auth).is_success
        assert c.get("/api/me", headers=auth).json()["is_admin"]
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


def test_editor(login):
    with TestClient(app) as c:
        auth = login(c)
        mod = login(c, "moderator")
        code = "edit-" + uuid4().hex[:8]
        path = "/api/events/" + code
        url = "/api/admin/" + code + "/content"
        assert c.post(
            "/api/admin", json={"code": code, "content": sample_content()}, headers=auth
        ).is_success
        content = c.get(path).json()
        assert content.pop("revision") == 1
        del content["state"]
        content["R"][0]["custom"][0] = ["a", "b", "c", "d", "e"]
        content["R"][0]["q"][0] = "Edited?"
        content["labels"]["period"] = "2027"
        content["stories"][0][0] = "Example"
        edit = {"revision": 1, "content": content}
        assert c.post(url, headers=mod, json=edit).status_code == 403
        assert c.post(url, json=edit).status_code == 401
        for changes in [
            {"short": [""] * 20},
            {"seeds": ["тест", "ТЕСТ"]},
            {"stories": [["x"]] * 20},
        ]:
            assert (
                c.post(url, headers=auth, json={**edit, "content": content | changes}).status_code
                == 422
            )
        assert c.post(url, headers=auth, json=edit).json() == {"revision": 2}
        assert c.post(url, headers=auth, json=edit).status_code == 409
        saved = c.get(path).json()
        assert saved == {**content, "revision": 2, "state": "open"}
        assert c.get(path + "/stats").json()["revision"] == 2
        vote = {"answers": [0] * 16, "token": uuid4().hex}
        assert c.post(path + "/vote", json=vote).status_code == 412
        assert c.post(path + "/vote", json=vote | {"revision": 2}).is_success
        assert c.post(url, headers=auth, json=edit | {"revision": 2}).status_code == 409
        copy = code + "-copy"
        assert c.post(
            "/api/admin", headers=auth, json={"code": copy, "content": content}
        ).is_success
        assert c.get(path + "/stats").json()["n"] == 1
        assert c.get("/api/events/" + copy + "/stats").json()["n"] == 0
        assert c.get("/api/events/" + copy).json()["R"] == content["R"]


def test_dynamic_structure(login):
    with TestClient(app) as c:
        auth = login(c)
        code = "dynamic-" + uuid4().hex[:8]
        path = "/api/events/" + code
        url = "/api/admin/" + code + "/content"
        assert c.post(
            "/api/admin", json={"code": code, "content": sample_content()}, headers=auth
        ).is_success
        content = sample_content() | {
            "R": [
                {
                    "title": "A",
                    "q": ["x", "y"],
                    "opts": ["a", "b"],
                    "custom": [None, list("abcdef")],
                },
                {"title": "B", "bonus": True, "q": ["z"], "opts": ["a", "b"]},
                {"title": "C", "q": ["w"], "opts": ["a", "b", "c"]},
            ],
            "short": ["x", "y", "z", "w"],
            "themes": list("ABC"),
            "hints": list("ABC"),
            "empty": list("ABC"),
            "stories": [[""] * n for n in (2, 6, 2, 3)],
        }

        def edit(changes):
            return c.post(url, headers=auth, json={"revision": 1, "content": content | changes})

        for rounds in [[], [r | {"bonus": True} for r in content["R"]]]:
            assert edit({"R": rounds}).status_code == 422
        for changes in [{"opts": ["a"]}, {"excluded": [0, 6]}, {"q": []}, {"custom": [None]}]:
            assert edit({"R": [content["R"][0] | changes, *content["R"][1:]]}).status_code == 422
        assert edit({}).is_success
        for a in [[1, 5, 0, 2], [1, 6, 2], [1, 5], [2, 0, 0]]:
            assert (
                c.post(
                    path + "/vote", json={"token": uuid4().hex, "answers": a, "revision": 2}
                ).status_code
                == 422
            )
        for _ in range(10):
            assert c.post(
                path + "/vote", json={"token": uuid4().hex, "answers": [1, 5, 2], "revision": 2}
            ).is_success
        assert c.get(path + "/stats").json()["rows"] == [[0, 10], [0, 0, 0, 0, 0, 10], [0, 0, 10]]


def test_directory(login):
    first, second, hidden = [uuid4().hex for _ in range(3)]
    opened = {"state": "open", "published": False}
    selected = opened | {"make_current": True}
    with TestClient(app) as c:
        auth = login(c)
        mod = login(c, "moderator")

        def directory():
            return c.get("/api/events", headers=auth).raise_for_status().json()

        def change(code, settings, headers=auth):
            return c.post("/api/admin/" + code, json=settings, headers=headers)

        for code in (first, second, hidden):
            content = sample_content() | {
                "labels": {"heading": "Встреча", "occasion": "Зима", "subtitle": "Старт"}
            }
            c.post(
                "/api/admin",
                json={"code": code, "listed": code != hidden, "content": content},
                headers=auth,
            ).raise_for_status()
        assert c.get("/api/events/" + hidden).is_success
        assert hidden not in [r["code"] for r in directory()]
        assert directory()[0]["code"] == second
        assert change(first, selected, mod).status_code == 403
        assert change(hidden, selected).status_code == 409
        change(first, selected).raise_for_status()
        rows = directory()
        assert sum(r["current"] for r in rows) == 1
        assert rows[0] == {
            "current": True,
            "code": first,
            "rounds": 5,
            "questions": 20,
            "title": "Встреча",
            "occasion": "Зима",
            "subtitle": "Старт",
            **opened,
        }
        assert c.get("/api/admin", headers=auth).json()["events"][0]["code"] == first
        change(first, opened).raise_for_status()
        assert c.get("/api/admin", headers=auth).json()["events"][0]["pinned"]
        change(first, opened | {"make_current": False}).raise_for_status()
        assert directory()[0]["code"] == second
        change(first, selected).raise_for_status()
        assert change(first, selected | {"state": "closed"}).status_code == 409
        assert directory()[0]["code"] == first
        change(first, opened | {"state": "closed"}).raise_for_status()
        assert directory()[0]["code"] == second
        assert any(r["code"] == first and r["state"] == "closed" for r in directory())
        change(first, opened | {"state": "archived"}).raise_for_status()
        change(second, opened | {"listed": False}).raise_for_status()
        change(second, opened).raise_for_status()
        assert {first, second, hidden}.isdisjoint(r["code"] for r in directory())


def test_accounts(login):
    with TestClient(app) as c:
        admin = login(c)
        assert c.get("/api/events").status_code == 401
        assert c.get("/api/users").status_code == 401
        assert c.post("/api/login", json={"login": "admin", "password": "wrong"}).status_code == 401
        first, second = uuid4().hex, uuid4().hex
        for name in (first, second):
            user = {"login": name, "password": uuid4().hex}
            uid = c.post("/api/users", headers=admin, json=user).raise_for_status().json()["id"]
            assert c.post("/api/users", headers=admin, json=user).status_code == 409
            headers = login(c, name, user["password"])
            if name == first:
                author = headers
            else:
                other = headers
            assert c.get("/api/users", headers=headers).status_code == 403
            assert c.post("/api/users", headers=headers, json=user).status_code == 403
            c.post(
                "/api/admin", json={"code": name, "content": sample_content()}, headers=headers
            ).raise_for_status()
            assert [r["code"] for r in c.get("/api/events", headers=headers).json()] == [name]
            assert [r["code"] for r in c.get("/api/admin", headers=headers).json()["events"]] == [
                name
            ]
        assert c.get("/api/events/" + first).is_success
        assert c.post(
            "/api/events/" + first + "/vote", json={"token": uuid4().hex, "answers": [0] * 16}
        ).is_success
        path = "/api/admin/" + first
        for suffix in ["/queue", "/export", "/screen"]:
            assert c.get(path + suffix, headers=other).status_code == 403
            assert c.get(path + suffix, headers=author).is_success
            assert c.get(path + suffix, headers=admin).is_success
        options = {"state": "open", "published": True, "make_current": True}
        assert c.post(path, headers=other, json=options).status_code == 403
        assert (
            c.post(
                path + "/content", headers=other, json={"content": sample_content(), "revision": 1}
            ).status_code
            == 403
        )
        assert (
            c.post(
                path + "/queue", headers=other, json={"phrase": "тест", "approve": True}
            ).status_code
            == 403
        )
        c.post(path, headers=author, json=options).raise_for_status()
        c.post("/api/admin/" + second, headers=admin, json=options).raise_for_status()
        assert c.get("/api/events", headers=author).json()[0]["code"] == first
        assert c.get("/api/events", headers=admin).json()[0]["code"] == second
        c.post(
            "/api/admin/" + second, headers=admin, json=options | {"make_current": False}
        ).raise_for_status()
        account = "/api/users/" + str(uid)
        update = {"is_active": False, "is_admin": False}
        assert c.post(account, headers=other, json=update).status_code == 403
        c.post(account, headers=admin, json=update).raise_for_status()
        assert c.get("/api/me", headers=other).status_code == 401
        assert c.post("/api/login", json=user).status_code == 401
        new_password = uuid4().hex
        c.post(
            account,
            headers=admin,
            json={"is_active": True, "is_admin": True, "password": new_password},
        ).raise_for_status()
        assert c.post("/api/login", json=user).status_code == 401
        elevated = login(c, second, new_password)
        assert c.get("/api/users", headers=elevated).is_success
        assert c.post(account, headers=elevated, json=update).status_code == 409
        c.post(
            "/api/password",
            headers=elevated,
            json={"previous": new_password, "password": user["password"]},
        ).raise_for_status()
        assert c.get("/api/me", headers=elevated).status_code == 401
        c.post("/api/logout", headers=author, json={}).raise_for_status()
        assert c.get("/api/me", headers=author).status_code == 401


def test_join_codes(login, monkeypatch):
    with TestClient(app) as c:
        auth = login(c)
        payload = {"content": sample_content(), "listed": False}

        def create():
            return c.post("/api/admin", headers=auth, json=payload).raise_for_status().json()

        def join(number):
            return c.post("/api/join", json={"join_code": number})

        first = create()
        code = first["code"]
        number = first["join_code"]
        assert len(number) == 6 and number.isdigit() and int(number) >= 100000
        assert join(number).json() == {"code": code}
        assert "join_code" not in c.get("/api/events/" + code).json()
        assert c.get("/api/events").status_code == 401
        path = "/api/admin/" + code
        assert c.get(path + "/screen").status_code == 401
        assert c.get(path + "/screen", headers=auth).json()["join_code"] == number
        assert "join_code" not in c.get(path + "/export", headers=auth).json()
        for bad in ["12", "12345a", "1234567", 123456, "１２３４５６"]:
            assert join(bad).status_code == 422
        assert join("000000").status_code == 404
        assert (
            c.post("/api/admin", json=payload | {"join_code": number}, headers=auth).status_code
            == 422
        )
        assert c.post("/api/admin", json=payload | {"code": code}, headers=auth).status_code == 409
        for state in ["closed", "archived", "open"]:
            c.post(path, headers=auth, json={"state": state, "published": True}).raise_for_status()
            assert join(number).status_code == (200 if state == "open" else 404)
        import secrets

        randbelow = secrets.randbelow
        picks = iter([int(number) - 100000])
        monkeypatch.setattr(secrets, "randbelow", lambda n: next(picks, randbelow(n)))
        second = create()
        assert second["join_code"] != number and second["code"] != code
        assert join(number).json() == {"code": code}
        assert join(second["join_code"]).json() == {"code": second["code"]}
