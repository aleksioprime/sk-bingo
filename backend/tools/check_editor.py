"""Exercise the editor using an isolated local event."""

import os
from uuid import uuid4

import httpx
from playwright.sync_api import sync_playwright

base = "http://localhost:5196"
code = "editor-" + uuid4().hex[:8]
key = os.environ["ADMIN_KEY"]
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome")
    page = browser.new_page(viewport={"width": 1280, "height": 920})
    page.set_default_timeout(6000)
    page.on("pageerror", lambda e: print("ERROR", e))
    page.goto(base + "/admin?event=" + code)
    page.get_by_label("Логин").fill("admin")
    page.locator("input[type=password]").fill(key)
    page.get_by_text("Войти").click()
    page.get_by_label("Идентификатор нового шаблона").fill(code)
    page.get_by_role("button", name="Создать по шаблону репетиции").click()
    page.locator("select").first.locator(f'option[value="{code}"]').wait_for(state="attached")
    edit = page.get_by_text("Редактировать вопросы и карточки")
    edit.click()
    page.wait_for_selector("aside img")
    assert page.locator("aside img").evaluate("img=>img.naturalWidth===1080")
    page.get_by_label("Текст вопроса").fill("Тестовая формулировка")
    page.get_by_label("Свои варианты").check()
    page.get_by_label("Вариант 1", exact=True).last.fill("Пример ответа")
    page.get_by_label("Текст для карточки").first.fill("Строка для проверки")
    page.get_by_text("Оформление и финал").click()
    page.get_by_label("Полугодие и год").fill("2027")
    page.get_by_text("Бонус 05", exact=True).click()
    page.set_viewport_size({"width": 375, "height": 812})
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.get_by_text("Сохранить изменения").click()
    page.get_by_text("Изменения сохранены", exact=False).wait_for()
    run = page.context.request.post(base + "/api/admin/" + code + "/runs", data={}).json()["code"]
    player = browser.new_page()
    player.goto(base + "/e/" + run)
    player.locator(".row button").first.click()
    player.get_by_text("Тестовая формулировка").wait_for()
    player.get_by_text("Пример ответа", exact=False).click()
    data = httpx.get(base + "/api/events/" + run).json()
    assert data["revision"] == 2 and data["labels"]["period"] == "2027"
    assert data["stories"][0][0] == "Строка для проверки"
    assert data["R"][0]["custom"][1] is None
    httpx.post(
        base + "/api/events/" + run + "/vote",
        json={"token": uuid4().hex, "revision": 2, "answers": [0] * 16},
    ).raise_for_status()
    page.get_by_text("Обновить", exact=True).click()
    edit.click()
    page.get_by_label("Сохранить как новый шаблон").check()
    page.get_by_label("Идентификатор копии").fill(code + "-copy")
    page.get_by_text("Создать копию").click()
    page.get_by_text("Изменения сохранены · " + code + "-copy").wait_for()
    copied = page.context.request.post(base + "/api/admin/" + code + "-copy/runs", data={}).json()[
        "code"
    ]
    assert httpx.get(base + "/api/events/" + copied + "/stats").json()["n"] == 0
    browser.close()
    print("Editor, preview, mobile layout and copy verified")
