"""Verify editor import/export on a local server with the demo template."""

import json
import os
from uuid import uuid4

from playwright.sync_api import sync_playwright

code = "exchange-" + uuid4().hex[:8]
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome")
    page = browser.new_page(viewport={"width": 375, "height": 812})
    page.set_default_timeout(6000)
    page.goto("http://localhost:5196/admin?event=demo")
    page.get_by_label("Логин").fill("admin")
    page.locator("input[type=password]").fill(os.environ["ADMIN_KEY"])

    def click(text):
        page.get_by_role("button", name=text, exact=True).click()

    click("Войти")
    with page.expect_download() as exported:
        click("Экспорт JSON")
    data = json.loads(exported.value.path().read_bytes())
    assert len(data["rounds"]) == 5
    page.get_by_role("link", name="Управление").click()
    page.locator("summary").first.click()
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    source = page.get_by_label("Или вставьте JSON")
    source.fill("{")
    click("Проверить и открыть как новое")
    page.get_by_text("Ошибка JSON", exact=False).wait_for()
    page.locator("input[type=file]").set_input_files(exported.value.path())
    click("Проверить и открыть как новое")
    page.wait_for_selector("aside img")
    page.get_by_label("Идентификатор бинго").fill(code)
    click("Сохранить бинго")
    page.get_by_text("Изменения сохранены · " + code).wait_for()
    with page.expect_download() as copied:
        click("Экспорт JSON")
    assert json.loads(copied.value.path().read_bytes()) == data
    page.locator("summary").first.click()
    with page.expect_download() as example:
        click("Скачать пример JSON")
    source.fill("```json\n" + example.value.path().read_text() + "\n```")
    click("Открыть для замены «" + data["labels"]["heading"] + "»")
    page.wait_for_selector("aside img")
    click("Сохранить изменения")
    page.get_by_text("Изменения сохранены · " + code).wait_for()
    with page.expect_download() as updated:
        click("Экспорт JSON")
    assert json.loads(updated.value.path().read_bytes()) == json.loads(
        example.value.path().read_bytes()
    )
    browser.close()
    print("JSON upload, paste, errors, download and replacement verified")
