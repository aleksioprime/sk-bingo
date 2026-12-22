"""Exercise the editor using an isolated local event."""

import os
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import httpx
from playwright.sync_api import sync_playwright

base = "http://localhost:5196"
title = "editor-" + uuid4().hex[:8]
key = os.environ["ADMIN_KEY"]
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome")
    page = browser.new_page(viewport={"width": 1280, "height": 920})
    page.set_default_timeout(6000)
    page.on("pageerror", lambda e: print("ERROR", e))
    page.goto(base + "/admin?event=demo")
    page.get_by_label("Логин").fill("admin")
    page.locator("input[type=password]").fill(key)
    page.get_by_text("Войти").click()
    page.get_by_role("button", name="Создать копию").click()
    dialog = page.get_by_role("dialog")
    field = dialog.get_by_label("Название копии")
    field.fill("   ")
    assert dialog.get_by_role("button", name="Создать копию").is_disabled()
    field.fill(title)
    with page.expect_response("**/api/admin/demo/copy") as response:
        dialog.get_by_role("button", name="Создать копию").click()
    assert response.value.ok
    page.wait_for_url(base + "/admin?event=b-*")
    code = parse_qs(urlsplit(page.url).query)["event"][0]
    page.get_by_role("combobox", name="Шаблон бинго").filter(has_text=title).wait_for()
    status = page.get_by_role("combobox", name="Статус шаблона")
    status.click()
    page.keyboard.press("End")
    page.keyboard.press("Escape")
    assert status.inner_text() == "Доступен для запуска"
    status.click()
    page.get_by_role("option", name="Запуск отключён").click()
    assert status.inner_text() == "Запуск отключён"
    status.press("Home")
    page.keyboard.press("Enter")
    assert status.inner_text() == "Доступен для запуска"
    edit = page.get_by_text("Редактировать вопросы и карточки")
    edit.click()
    page.wait_for_selector("aside img")
    assert page.locator("aside img").evaluate("img=>img.naturalWidth===1080")
    page.get_by_label("Текст вопроса").fill("Тестовая формулировка")
    page.get_by_label("Свои варианты").check()
    page.get_by_label("Вариант 1", exact=True).last.fill("Пример ответа")
    page.get_by_label("Текст для карточки").first.fill("Строка для проверки")
    exclude = page.get_by_role("combobox", name="Исключить из расчёта процентов")
    exclude.click()
    page.get_by_role("option", name="Учитывать все ответы").click()
    assert exclude.inner_text() == "Учитывать все ответы"
    page.get_by_role("link", name="Все бинго").click()
    page.get_by_role("dialog").get_by_text("Отмена").click()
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
    assert data["R"][0]["excluded"][0] is None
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
