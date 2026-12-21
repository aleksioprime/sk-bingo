"""Check the home page and organizer selection on a local server with demo."""

import os
from uuid import uuid4

import httpx
from playwright.sync_api import sync_playwright

base = "http://localhost:5196"
key = os.environ["ADMIN_KEY"]
code = "catalog-" + uuid4().hex[:8]
with httpx.Client(base_url=base, trust_env=False) as api, sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome", args=["--no-proxy-server"])
    page = browser.new_page(viewport={"width": 320, "height": 720})
    page.set_default_timeout(6000)
    calls = []
    page.on("request", lambda r: calls.append(r.url))
    page.goto(base)
    page.get_by_label("Логин").fill("admin")
    page.get_by_label("Пароль").fill(key)
    page.get_by_role("button", name="Войти").click()
    page.wait_for_selector(".catalog .start")
    api.cookies.update({c["name"]: c["value"] for c in page.context.cookies()})
    assert not any("/api/events/" in url for url in calls)
    content = api.get("/api/events/demo").raise_for_status().json()
    del content["state"], content["revision"]
    content["labels"]["heading"] = "Проверка каталога"
    url = "/api/admin/" + code
    api.post(
        "/api/admin", json={"code": code, "listed": False, "content": content}
    ).raise_for_status()
    try:
        page.reload()
        page.wait_for_selector(".catalog .start")
        assert not page.locator(f'a[href="/e/{code}"]').count()
        page.goto(base + "/admin?event=" + code)
        page.locator(".box").filter(has_text="Экспорт JSON").get_by_label(
            "Показывать на главной"
        ).check()
        page.get_by_role("button", name="Сделать текущим").click()
        page.get_by_role("status").filter(has_text="Проверка каталога").wait_for()
        page.get_by_role("link", name="Все бинго").click()
        page.locator(".current h2").filter(has_text="Проверка каталога").wait_for()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert page.locator(".current .start").get_attribute("href") == "/e/" + code
        page.locator(".current .start").click()
        page.wait_for_selector(".row")
        assert page.url == base + "/e/" + code
        page.get_by_role("link", name="Все бинго").click()
        page.locator(".current .project").click()
        page.wait_for_selector(".qr")
        assert page.url == base + "/e/" + code + "/screen"
        api.post(url, json={"state": "closed", "published": True}).raise_for_status()
        page.goto(base)
        card = page.locator("li.closed").filter(has_text="Проверка каталога")
        card.get_by_role("link", name="Итоги").wait_for()
        assert not card.locator(".start").count()
        print("Directory, selection, participant, projector and closed event verified")
    finally:
        api.post(url, json={"state": "archived", "published": False}).raise_for_status()
        browser.close()
