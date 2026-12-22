"""Full local browser test for a new variable-length event."""

import os
from uuid import uuid4

import httpx
from playwright.sync_api import sync_playwright

base = "http://localhost:5196"
code = "structure-" + uuid4().hex[:8]
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome")
    errors = []
    page = browser.new_page(viewport={"width": 1280, "height": 920})
    page.set_default_timeout(6000)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "/admin")
    page.get_by_label("Логин").fill("admin")
    page.locator("input[type=password]").fill(os.environ["ADMIN_KEY"])

    def click(name):
        page.get_by_role("button", name=name, exact=True).click()

    click("Войти")
    click("Новое бинго с нуля")
    page.get_by_label("Идентификатор шаблона").fill(code)
    page.locator("summary").last.click()
    click("+ Добавить общий вариант")
    click("+ Добавить вопрос")
    page.get_by_label("Свои варианты").check()
    for _ in range(4):
        click("+ Добавить вариант ответа")
    page.get_by_label("Текст для карточки").last.fill("Пример для последнего ответа")
    click("вариант 7 выше")
    click("Удалить вариант 7")
    page.get_by_role("dialog").get_by_role("button", name="Удалить вариант").click()
    for _ in range(4):
        click("+ Добавить вопрос")
    click("Удалить вопрос")
    page.get_by_role("dialog").get_by_role("button", name="Удалить вопрос").click()
    click("+ Добавить раунд")
    click("Оформление и финал")
    click("Добавить фразу")
    page.get_by_label("Фраза 3", exact=True).fill("проверить идею")
    click("Раунд 02")
    page.get_by_label("Бонусный раунд").check()
    for _ in range(5):
        click("+ Добавить раунд")
    click("Удалить раунд")
    page.get_by_role("dialog").get_by_role("button", name="Удалить раунд").click()
    click("раунд выше")
    page.wait_for_function("document.querySelector('aside img')?.naturalHeight===2136")
    click("Создать шаблон")
    page.get_by_text("Изменения сохранены · " + code).wait_for()
    run = page.context.request.post(base + "/api/admin/" + code + "/runs", data={}).json()["code"]
    url = base + "/e/" + run
    api = base + "/api/events/" + run
    data = httpx.get(api).raise_for_status().json()
    assert data["seeds"][2] == "проверить идею"
    assert data["stories"][1][5] == "Пример для последнего ответа"
    page.goto(url)
    page.wait_for_selector(".row")
    assert page.locator(".row button").count() == 10
    page.set_viewport_size({"width": 375, "height": 812})
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    click("Начать →")
    for count in (3, 6, 3, 3, 3, 2, 2, 2, 2, 2):
        assert page.locator(".opts button").count() == count
        page.locator(".opts button").last.click()
    with page.expect_request("**/vote") as sent:
        click("Отправить и увидеть портрет →")
    answers = [2, 5, 2, 2, 2, 1, 1, 1, 1]
    assert sent.value.post_data_json["answers"] == answers
    page.wait_for_function("document.querySelector('#pic')?.naturalHeight===2136")
    page.get_by_label("Скрыть бонус").check()
    page.wait_for_function("document.querySelector('#pic').naturalHeight===1920")
    for _ in range(9):
        httpx.post(
            api + "/vote", json={"token": uuid4().hex, "answers": answers}
        ).raise_for_status()
    page.goto(url + "/results")
    page.wait_for_selector(".chart")
    assert page.locator(".chart:visible").count() == 3
    click("02")
    assert page.locator(".chart:visible").count() == 6
    click("Раунд 03")
    with page.expect_download() as download:
        click("Сводка в CSV")
    assert len(download.value.path().read_text().splitlines()) == 27
    page.goto(url + "/screen")
    page.wait_for_selector(".qr")
    for _ in range(11):
        page.keyboard.press("ArrowRight")
    page.get_by_text(data["reflection"]).wait_for()
    assert not errors, errors
    print("New event, editing, privacy, PNG, statistics, CSV and screen verified")
    browser.close()
