"""Simulate offline play and a lost acknowledgement against a local demo."""

import os

import httpx
from playwright.sync_api import sync_playwright

base = "http://localhost:5196"
with httpx.Client(base_url=base, trust_env=False) as api, sync_playwright() as pw:
    api.post(
        "/api/login", json={"login": "admin", "password": os.environ["ADMIN_KEY"]}
    ).raise_for_status()
    browser = pw.chromium.launch(channel="chrome", args=["--no-proxy-server"])
    for lost_ack in (False, True):
        created = api.post("/api/admin/demo/runs", json={}).raise_for_status().json()
        code = created["code"]
        path = "/api/events/" + code
        manage = "/api/runs/" + code
        page = browser.new_page(viewport={"width": 320, "height": 720})
        page.set_default_timeout(8000)
        requests = []

        def intercept(route, _request, requests=requests, lost_ack=lost_ack, manage=manage):
            requests.append(route.request.post_data_json)
            if lost_ack and len(requests) == 1:
                assert route.fetch().ok
                api.post(manage, json={"end": True}).raise_for_status()
                route.abort()
            else:
                route.continue_()

        page.route("**/vote", intercept)
        page.goto(base + "/e/" + code)
        page.locator(".connected").wait_for()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.locator(".row button").first.click()
        page.locator(".opts button").first.click()
        question = page.locator(".box h3").inner_text()
        page.reload()
        page.locator(".opts button").first.wait_for()
        assert page.locator(".box h3").inner_text() == question
        for _ in range(19):
            page.locator(".opts button").first.click()
        page.locator("textarea").fill("Личная запись")
        page.reload()
        page.locator("textarea").wait_for()
        assert not requests
        if not lost_ack:
            page.context.set_offline(True)
            page.get_by_text("Нет сети", exact=False).wait_for()
        page.get_by_text("Отправить и увидеть портрет").click()
        page.get_by_text("Анкета ждёт отправки", exact=False).wait_for()
        if lost_ack:
            page.reload()
        else:
            assert not requests
            page.context.set_offline(False)
        page.get_by_text("Ответы приняты").wait_for()
        assert len(requests) == (2 if lost_ack else 1)
        assert requests[0] == requests[-1] and "note" not in requests[0]
        assert api.get(path + "/stats").json()["n"] == 1
        if not lost_ack:
            api.post(manage, json={"end": True}).raise_for_status()
        page.get_by_text("Приём ответов закрыт.").wait_for()
        api.post(
            manage + "/delete", json={"expected_n": 1, "confirm_join_code": created["join_code"]}
        ).raise_for_status()
        unavailable = page.get_by_role("alert")
        unavailable.get_by_role("heading", name="Сессия удалена").wait_for()
        link = unavailable.get_by_role("link", name="Присоединиться по коду")
        assert link.get_attribute("href") == "/join"
        page.close()
        print("Lost acknowledgement OK" if lost_ack else "Offline queue OK")
    # The results screen still works in browsers where EventSource is unavailable.
    fallback_run = api.post("/api/admin/demo/runs", json={}).raise_for_status().json()
    code = fallback_run["code"]
    fallback = browser.new_page()
    fallback.add_init_script("window.EventSource = undefined")
    fallback.goto(base + "/e/" + code)
    fallback.get_by_text("Обновление каждые 5 секунд").wait_for(timeout=7000)
    api.post("/api/runs/" + code, json={"end": True}).raise_for_status()
    fallback.get_by_text("Приём ответов закрыт.").wait_for(timeout=8000)
    api.post(
        "/api/runs/" + code + "/delete",
        json={"expected_n": 0, "confirm_join_code": fallback_run["join_code"]},
    ).raise_for_status()
    print("HTTP fallback OK")
    browser.close()
    api.post("/api/logout", json={}).raise_for_status()
