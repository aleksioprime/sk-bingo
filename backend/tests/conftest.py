import os

import pytest


@pytest.fixture
def login():
    def headers(client, name="admin", password=None):
        credentials = {"login": name, "password": password or os.environ[name.upper() + "_KEY"]}
        response = client.post("/api/login", json=credentials).raise_for_status()
        client.cookies.clear()
        return {"Cookie": "bingo_session=" + response.cookies["bingo_session"]}

    return headers
