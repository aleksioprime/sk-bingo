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
    page.get_by_role("heading", name="Мои бинго").wait_for()
    page.get_by_role("link", name="Новое бинго").wait_for()
    page.get_by_role("button", name="Запустить", exact=True).first.wait_for()
    page.get_by_role("link", name="История", exact=True).first.wait_for()
    api.cookies.update({c["name"]: c["value"] for c in page.context.cookies()})
    assert not any("/api/events/" in url for url in calls)
    content = api.get("/api/admin/demo/content").raise_for_status().json()
    del content["state"], content["revision"]
    content["labels"]["heading"] = "Проверка каталога"
    url = "/api/admin/" + code
    api.post(
        "/api/admin", json={"code": code, "listed": False, "content": content}
    ).raise_for_status()
    try:
        page.reload()
        page.wait_for_selector(".catalog .start")
        assert not page.locator(f'a[href="/settings/{code}"]').count()
        page.get_by_role("link", name="Управление").click()
        page.get_by_role("heading", name="Управление бинго").wait_for()
        assert page.locator("#history").count() == 0
        page.locator('a[href="/settings/demo"]').wait_for()
        assert "#demo" not in page.locator("body").inner_text()
        page.locator('a[href="/settings/demo"]').click()
        page.get_by_text("Редактировать вопросы и карточки").wait_for()
        assert "#demo" not in page.locator("body").inner_text()
        page.get_by_role("link", name="Управление").click()
        page.get_by_label("Поиск бинго").fill(code)
        page.get_by_role("combobox", name="Фильтр по статусу").click()
        page.get_by_role("option", name="Скрыты из каталога").click()
        assert page.locator("li").count() == 1
        page.get_by_role("link", name="Настройки").click()
        page.wait_for_url(base + "/settings/" + code)
        page.get_by_role("heading", name="Настройки бинго").wait_for()
        assert not page.get_by_text("Новое бинго").count()
        page.goto(base + "/admin?event=" + code)
        page.wait_for_url(base + "/settings/" + code)
        page.locator(".box").filter(has_text="Экспорт JSON").get_by_label(
            "Показывать на главной"
        ).check()
        page.get_by_role("button", name="Сделать текущим").click()
        page.get_by_role("status").filter(has_text="Проверка каталога").wait_for()
        page.get_by_role("link", name="Мои бинго").click()
        page.locator(".current h2").filter(has_text="Проверка каталога").wait_for()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.locator(".current .start").click()
        page.wait_for_selector(".qr")
        first = page.url
        number = page.locator(".join-code").inner_text()
        page.get_by_role("link", name="Мои бинго").click()
        page.locator(".current .project").click()
        page.wait_for_selector(".qr")
        assert page.url == first and page.locator(".join-code").inner_text() == number
        page.get_by_text("Завершить сессию", exact=True).click()
        page.get_by_role("dialog").get_by_role("button", name="Завершить сессию").click()
        page.get_by_text("Сессия завершена", exact=True).wait_for()
        page.get_by_role("link", name="Мои бинго").click()
        page.locator(".current .start").click()
        page.wait_for_selector(".qr")
        assert page.url != first and page.locator(".join-code").inner_text() != number
        page.get_by_text("История и модерация").click()
        page.wait_for_selector(".history-list")
        assert page.locator(".history-list button").count() == 2
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.get_by_text("Завершить сессию", exact=True).click()
        page.get_by_role("dialog").get_by_role("button", name="Завершить сессию").click()
        page.locator(".history-list button").filter(has_text="Идёт").wait_for(state="detached")
        print("Directory, selection, independent sessions, resume, history and closing verified")
    finally:
        api.post(url, json={"state": "archived", "published": False}).raise_for_status()
        browser.close()
