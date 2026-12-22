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


def launch(client, headers, template):
    return (
        client.post("/api/admin/" + template + "/runs", json={}, headers=headers)
        .raise_for_status()
        .json()
    )


def test_session(login):
    content = sample_content()
    with TestClient(app) as c:
        auth = login(c)
        mod = login(c, "moderator")
        code = "test-" + uuid4().hex[:8]
        path = "/api/events/" + code
        root = "/api/admin"
        assert c.get(root).status_code == 401
        assert c.post(root, json={"code": code, "content": content}, headers=mod).status_code == 403
        assert c.post(root, json={"code": code}, headers=auth).status_code == 422
        assert c.post(root, json={"code": code, "content": content}, headers=auth).is_success
        assert c.get("/api/me", headers=auth).json()["is_admin"]
        code = launch(c, auth, code)["code"]
        path = "/api/events/" + code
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
        assert c.post(
            "/api/runs/" + code, headers=auth, json={"end": True, "published": False}
        ).is_success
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
        assert c.get(path).status_code == 404
        content = c.get(url, headers=auth).json()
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
        path = "/api/events/" + launch(c, auth, code)["code"]
        saved = c.get(path).json()
        assert saved == {**content, "revision": 2, "state": "open"}
        assert c.get(path + "/stats").json()["revision"] == 2
        vote = {"answers": [0] * 16, "token": uuid4().hex}
        assert c.post(path + "/vote", json=vote).status_code == 412
        assert c.post(path + "/vote", json=vote | {"revision": 2}).is_success
        updated = content | {"reflection": "Изменено"}
        assert c.post(url, headers=auth, json={"revision": 2, "content": updated}).is_success
        assert c.get(path).json() == saved
        newer = "/api/events/" + launch(c, auth, code)["code"]
        assert c.get(newer).json()["reflection"] == "Изменено"
        assert c.get(newer + "/stats").json()["n"] == 0
        copy = code + "-copy"
        assert c.post(
            "/api/admin", headers=auth, json={"code": copy, "content": content}
        ).is_success
        assert c.get(path + "/stats").json()["n"] == 1
        copy = launch(c, auth, copy)["code"]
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
        path = "/api/events/" + launch(c, auth, code)["code"]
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
        assert c.get("/api/events/" + hidden).status_code == 404
        assert hidden not in [r["code"] for r in directory()]
        assert directory()[0]["code"] == second
        assert change(first, selected, mod).status_code == 403
        assert change(hidden, selected).status_code == 409
        change(first, selected).raise_for_status()
        rows = directory()
        assert sum(r["current"] for r in rows) == 1
        assert rows[0] == {
            "current": True,
            "runs": 0,
            "active_count": 0,
            "active_code": None,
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
        assert c.post("/api/admin/" + first + "/runs", headers=other, json={}).status_code == 403
        run = launch(c, author, first)["code"]
        for params in [{"event": first}, {"session": run}, {"event": first, "session": run}]:
            assert c.get("/api/admin", params=params, headers=other).json()["events"] == []
            scoped = c.get("/api/admin", params=params, headers=admin).json()["events"]
            assert len(scoped) == 1 and scoped[0]["code"] == first
            assert scoped[0]["runs"][0]["code"] == run
        assert (
            c.get("/api/admin", params={"session": run, "event": second}, headers=admin).json()[
                "events"
            ]
            == []
        )
        brief = c.get("/api/admin?overview=true", headers=author).json()["events"]
        assert len(brief) == 1 and brief[0]["runs"] == 1
        public = "/api/events/" + run
        for headers in [admin, author]:
            assert c.get(public, headers=headers).raise_for_status().json()["can_manage"] is True
        for headers in [{}, {"Cookie": "bingo_session=expired"}, other, login(c, "moderator")]:
            info = c.get(public, headers=headers).raise_for_status().json()
            assert not info.get("can_manage")
            assert "owner_id" not in info and "join_code" not in info
        assert c.post(
            "/api/events/" + run + "/vote", json={"token": uuid4().hex, "answers": [0] * 16}
        ).is_success
        path = "/api/admin/" + first
        duplicate = path + "/copy"
        assert c.post(duplicate, json={}).status_code == 401
        for denied in [other, login(c, "moderator")]:
            assert c.post(duplicate, headers=denied, json={}).status_code == 403
        assert c.post(duplicate, headers=author, json={"heading": " "}).status_code == 422
        assert c.post(duplicate, headers=author, json={"code": first}).status_code == 409
        source = c.get(path + "/content", headers=author).raise_for_status().json()
        for actor in (author, admin):
            copy = (
                c.post(duplicate, headers=actor, json={"heading": "Новая игра", "listed": False})
                .raise_for_status()
                .json()["code"]
            )
            copied = (
                c.get("/api/admin/" + copy + "/content", headers=actor).raise_for_status().json()
            )
            assert copied == source | {"labels": source["labels"] | {"heading": "Новая игра"}}
            entry = next(
                e for e in c.get("/api/admin", headers=actor).json()["events"] if e["code"] == copy
            )
            assert not entry["runs"] and not entry["listed"]
            assert entry["owner"] == ("admin" if actor == admin else first)
        assert c.get(path + "/content", headers=author).json() == source
        run_path = "/api/admin/" + run
        assert c.post("/api/runs/" + run, headers=other, json={"end": True}).status_code == 403
        for target in [
            run_path + "/queue",
            path + "/export",
            path + "/content",
            run_path + "/screen",
        ]:
            assert c.get(target, headers=other).status_code == 403
            assert c.get(target, headers=author).is_success
            assert c.get(target, headers=admin).is_success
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
                run_path + "/queue", headers=other, json={"phrase": "тест", "approve": True}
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

        template = create()
        assert "join_code" not in template
        slug = template["code"]
        first = launch(c, auth, slug)
        code = first["code"]
        number = first["join_code"]
        assert len(number) == 6 and number.isdigit() and int(number) >= 100000
        assert join(number).json() == {"code": code}
        assert "join_code" not in c.get("/api/events/" + code).json()
        assert c.get("/api/events").status_code == 401
        path = "/api/admin/" + code
        assert c.get(path + "/screen").status_code == 401
        assert c.get(path + "/screen", headers=auth).json()["join_code"] == number
        assert (
            "join_code"
            not in c.get("/api/admin/" + slug + "/export", headers=auth).raise_for_status().json()
        )
        for bad in ["12", "12345a", "1234567", 123456, "１２３４５６"]:
            assert join(bad).status_code == 422
        assert join("000000").status_code == 404
        assert (
            c.post("/api/admin", json=payload | {"join_code": number}, headers=auth).status_code
            == 422
        )
        assert c.post("/api/admin", json=payload | {"code": slug}, headers=auth).status_code == 409
        assert (
            c.post(
                "/api/admin/" + slug, json={"state": "archived", "published": False}, headers=auth
            ).status_code
            == 409
        )
        import secrets

        randbelow = secrets.randbelow
        picks = iter([int(number) - 100000])
        monkeypatch.setattr(secrets, "randbelow", lambda n: next(picks, randbelow(n)))
        second = launch(c, auth, slug)
        assert second["join_code"] != number and second["code"] != code
        assert join(number).json() == {"code": code}
        assert join(second["join_code"]).json() == {"code": second["code"]}

        other = second["code"]
        vote = {"token": uuid4().hex, "answers": [0] * 16, "phrase": "первая группа"}
        for run in (code, other):
            target = "/api/events/" + run
            assert c.get(target + "/stats").json()["n"] == 0
            c.post(target + "/vote", json=vote).raise_for_status()
            assert c.get(target + "/stats").json()["n"] == 1
        c.post(
            path + "/queue", headers=auth, json={"phrase": "первая группа", "approve": True}
        ).raise_for_status()
        assert c.get("/api/events/" + code + "/stats").json()["tags"] == {"первая группа": 1}
        assert c.get("/api/events/" + other + "/stats").json()["tags"] == {}
        c.post("/api/runs/" + code, headers=auth, json={"end": True}).raise_for_status()
        assert join(number).status_code == 404
        assert (
            c.post("/api/events/" + code + "/vote", json=vote | {"token": uuid4().hex}).status_code
            == 409
        )
        assert c.post("/api/runs/" + code, headers=auth, json={"state": "open"}).status_code == 422
        assert join(second["join_code"]).json() == {"code": other}
        assert (
            c.post(
                "/api/admin/" + slug + "/runs", headers=login(c, "moderator"), json={}
            ).status_code
            == 403
        )
        history = next(
            e["runs"]
            for e in c.get("/api/admin", headers=auth).json()["events"]
            if e["code"] == slug
        )
        assert [r["code"] for r in history] == [other, code]
        assert history[1]["ended"] and history[1]["state"] == "closed" and history[1]["n"] == 1
        assert history[0]["state"] == "open" and not history[0]["ended"]


def test_delete_completed_run(login):
    with TestClient(app) as c:
        admin = login(c)
        moderator = login(c, "moderator")

        def organizer():
            credentials = {"login": uuid4().hex, "password": uuid4().hex}
            c.post("/api/users", headers=admin, json=credentials).raise_for_status()
            return login(c, credentials["login"], credentials["password"])

        author, other = organizer(), organizer()
        slug = (
            c.post("/api/admin", headers=author, json={"content": sample_content()})
            .raise_for_status()
            .json()["code"]
        )
        first, second = [launch(c, author, slug) for _ in range(2)]
        code = first["code"]
        public = "/api/events/" + code
        path = "/api/runs/" + code
        delete = path + "/delete"
        confirm = {"confirm_join_code": first["join_code"], "expected_n": 10}

        def history():
            return (
                c.get("/api/admin", headers=author).raise_for_status().json()["events"][0]["runs"]
            )

        for i in range(10):
            c.post(
                public + "/vote",
                json={
                    "token": uuid4().hex,
                    "answers": [0] * 16,
                    "phrase": "тест" if i % 2 else "на проверку",
                },
            ).raise_for_status()
        assert c.get(public + "/stats").json()["tags"] == {"тест": 5}
        assert c.get("/api/admin/" + code + "/queue", headers=author).json() == [
            {"phrase": "на проверку", "amount": 5}
        ]
        assert c.post(delete, headers=admin, json=confirm).status_code == 409
        c.post(path, headers=author, json={"end": True}).raise_for_status()
        before = history()
        assert c.post(delete, json=confirm).status_code == 401
        for denied in [moderator, other]:
            assert c.post(delete, headers=denied, json=confirm).status_code == 403
        assert (
            c.post(
                delete, headers={**author, "sec-fetch-site": "cross-site"}, json=confirm
            ).status_code
            == 403
        )
        assert c.post(delete, headers=author, json={}).status_code == 422
        for mismatch in [{"confirm_join_code": second["join_code"]}, {"expected_n": 0}]:
            assert c.post(delete, headers=author, json=confirm | mismatch).status_code == 409
        assert history() == before
        assert c.get(public + "/stats").json()["n"] == 10
        c.post(delete, headers=author, json=confirm).raise_for_status()
        assert c.post(delete, headers=author, json=confirm).status_code == 403
        assert history() == [r for r in before if r["code"] == second["code"]]
        for suffix in ["", "/stats"]:
            assert c.get(public + suffix).status_code == 404
        assert c.post("/api/join", json={"join_code": first["join_code"]}).status_code == 404
        assert c.get("/api/admin/" + code + "/queue", headers=admin).status_code == 403
        assert c.get("/api/admin/" + slug + "/content", headers=author).is_success
        assert c.post("/api/join", json={"join_code": second["join_code"]}).json() == {
            "code": second["code"]
        }
        second_path = "/api/runs/" + second["code"]
        c.post(second_path, headers=author, json={"end": True}).raise_for_status()
        c.post(
            second_path + "/delete",
            headers=admin,
            json={"confirm_join_code": second["join_code"], "expected_n": 0},
        ).raise_for_status()
        assert history() == []
        assert launch(c, author, slug)["code"] != code


def test_launch_retry_and_stale_tabs(login):
    with TestClient(app) as c:
        auth = login(c)
        template = "launch-" + uuid4().hex[:8]
        c.post(
            "/api/admin", json={"code": template, "content": sample_content()}, headers=auth
        ).raise_for_status()
        path = f"/api/admin/{template}/runs"
        first = {"request_id": uuid4().hex, "expected_active": 0}
        run = c.post(path, json=first, headers=auth).raise_for_status().json()
        assert c.post(path, json=first, headers=auth).json() == run
        second = {"request_id": uuid4().hex, "expected_active": 0}
        assert c.post(path, json=second, headers=auth).status_code == 409
        second["expected_active"] = 1
        extra = c.post(path, json=second, headers=auth).raise_for_status().json()
        assert extra["join_code"] != run["join_code"]
        assert c.get("/api/events/" + run["code"]).is_success


def test_profiles_and_transfer(login):
    with TestClient(app) as c:
        admin = login(c)
        slug = "class-" + uuid4().hex[:8]
        credentials = {"login": slug + "@example.org", "password": uuid4().hex}
        uid = (
            c.post("/api/users", headers=admin, json=credentials | {"display_name": "Организатор"})
            .raise_for_status()
            .json()["id"]
        )
        org = login(c, credentials["login"].upper(), credentials["password"])
        assert c.get("/api/me", headers=org).json()["display_name"] == "Организатор"
        c.post(
            "/api/admin", json={"code": slug, "content": sample_content()}, headers=admin
        ).raise_for_status()
        path = "/api/admin/" + slug
        assert c.get(path + "/content", headers=org).status_code == 403
        body = {"owner": credentials["login"], "expected_owner": "admin"}
        assert c.post(path + "/owner", headers=org, json=body).status_code == 403
        assert (
            c.post(path + "/owner", headers=admin, json=body | {"owner": "moderator"}).status_code
            == 422
        )
        c.post(path + "/owner", headers=admin, json=body).raise_for_status()
        assert c.post(path + "/owner", headers=admin, json=body).status_code == 409
        assert c.get(path + "/content", headers=org).is_success
        assert c.get("/api/users", headers=org).status_code == 403
        launch(c, org, slug)
        assert (
            c.post(
                path + "/owner",
                headers=admin,
                json={"owner": "admin", "expected_owner": credentials["login"]},
            ).status_code
            == 409
        )
        update = {"is_active": True, "is_admin": False, "login": "admin", "password": uuid4().hex}
        assert c.post(f"/api/users/{uid}", headers=admin, json=update).status_code == 409
        assert c.get("/api/me", headers=org).is_success
        password = {
            "previous": credentials["password"],
            "password": uuid4().hex,
            "display_name": "Новое имя",
        }
        assert (
            c.post("/api/password", headers=org, json=password | {"login": "another"}).status_code
            == 403
        )
        c.post("/api/password", headers=org, json=password).raise_for_status()
        assert c.get("/api/me", headers=org).status_code == 401
        renewed = login(c, credentials["login"], password["password"])
        assert c.get("/api/me", headers=renewed).json()["display_name"] == "Новое имя"


def test_profile_independent_save(login):
    with TestClient(app) as c:
        admin = login(c)
        account = {"login": "edit-" + uuid4().hex[:8], "password": uuid4().hex}
        uid = c.post("/api/users", headers=admin, json=account).raise_for_status().json()["id"]
        auth = login(c, account["login"], account["password"])
        path = "/api/profile"
        assert c.post(path, json={}).status_code == 401
        assert c.post(path, headers=auth, json={"login": "other"}).status_code == 403
        assert c.post(path, headers=auth, json={"is_admin": True}).status_code == 422
        assert (
            c.post(path, headers=auth, json={"display_name": " Имя "}).json()["display_name"]
            == "Имя"
        )
        assert c.get("/api/me", headers=auth).json()["display_name"] == "Имя"
        c.post(
            "/api/users/" + str(uid), headers=admin, json={"is_active": True, "is_admin": True}
        ).raise_for_status()
        auth = login(c, account["login"], account["password"])
        second = login(c, account["login"], account["password"])
        change = {"login": "new-" + uuid4().hex[:8]}
        assert c.post(path, headers=auth, json=change).status_code == 422
        assert c.post(path, headers=auth, json=change | {"previous": "wrong"}).status_code == 403
        change["previous"] = account["password"]
        assert c.post(path, headers=auth, json=change | {"login": "admin"}).status_code == 409
        assert c.get("/api/me", headers=second).is_success
        assert c.post(path, headers=auth, json=change).json()["login"] == change["login"]
        assert c.get("/api/me", headers=second).status_code == 401
        assert c.get("/api/me", headers=auth).is_success
        login(c, change["login"], account["password"])
