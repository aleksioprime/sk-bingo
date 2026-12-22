"""Verify cancellation, removal and history refresh with local disposable sessions."""

import os
from uuid import uuid4

import httpx
from playwright.sync_api import sync_playwright

base = "http://localhost:5196"
template = "delete-" + uuid4().hex[:8]
with httpx.Client(base_url=base, trust_env=False) as api, sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome", args=["--no-proxy-server"])
    page = browser.new_page(viewport={"width": 320, "height": 740})
    page.set_default_timeout(6000)
    page.goto(base + "/login")
    page.get_by_label("Логин").fill("admin")
    page.get_by_label("Пароль").fill(os.environ["ADMIN_KEY"])
    page.get_by_role("button", name="Войти").click()
    page.wait_for_selector(".catalog")
    api.cookies.update({c["name"]: c["value"] for c in page.context.cookies()})
    api.post("/api/admin/demo/copy", json={"code": template, "listed": False}).raise_for_status()
    path = "/api/admin/" + template
    first, second = [api.post(path + "/runs", json={}).raise_for_status().json() for _ in range(2)]
    target = "/api/events/" + first["code"]
    api.post(
        target + "/vote", json={"token": uuid4().hex, "answers": [0] * 16, "phrase": "проверка"}
    ).raise_for_status()
    api.post("/api/runs/" + first["code"], json={"end": True}).raise_for_status()
    page.goto(base + "/admin?session=" + first["code"] + "#history")
    history = page.locator("#history")
    dialog = page.get_by_role("dialog")
    remove = history.get_by_role("button", name="Удалить сессию")
    remove.click()
    dialog.get_by_text("Удалить сессию " + first["join_code"] + "?").wait_for()
    assert "Анкет · 1" in dialog.inner_text()
    assert dialog.evaluate("d=>d.scrollWidth<=d.clientWidth")
    assert dialog.get_by_text("Отмена").evaluate("b=>b===document.activeElement")
    page.keyboard.press("Escape")
    dialog.wait_for(state="hidden")
    remove.click()
    dialog.get_by_text("Отмена").click()
    assert api.get(target + "/stats").json()["n"] == 1
    assert history.locator(".history-list button").count() == 2
    remove.click()
    dialog.get_by_text("Удалить навсегда").click()
    history.get_by_role("status").wait_for()
    assert history.locator(".history-list button").count() == 1
    assert remove.count() == 0
    assert api.get(target).status_code == 404
    assert api.get("/api/events/" + second["code"]).is_success
    assert page.url == base + "/settings/" + template + "#history"
    page.reload()
    history.get_by_text("Завершить сессию", exact=True).wait_for()
    assert history.locator(".history-list button").count() == 1
    history.get_by_text("Завершить сессию", exact=True).click()
    page.get_by_role("dialog").get_by_role("button", name="Завершить сессию").click()
    remove.click()
    dialog.get_by_text("Удалить навсегда").click()
    history.get_by_text("Сессий пока нет.", exact=False).wait_for()
    page.reload()
    history.get_by_text("Сессий пока нет.", exact=False).wait_for()
    assert api.get(path + "/content").is_success
    print("Cancel, Escape, permanent deletion, other session, empty history and template verified")
    browser.close()
