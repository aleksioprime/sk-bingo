"""Verify code and QR entry for a local event created before the migration."""

import os

from playwright.sync_api import sync_playwright

base = "http://localhost:5196"
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome", args=["--no-proxy-server"])
    host = browser.new_page(viewport={"width": 1280, "height": 720})
    host.set_default_timeout(6000)
    host.goto(base + "/login")
    assert host.locator("#join-code").count() == 0
    host.get_by_label("Логин").fill("admin")
    host.get_by_label("Пароль").fill(os.environ["ADMIN_KEY"])
    host.get_by_role("button", name="Войти").click()
    host.on("dialog", lambda d: d.accept())
    host.locator("li").filter(has_text="Пример").first.locator(".start").click()
    host.wait_for_selector(".qr")
    number = host.locator(".join-code").inner_text()
    assert len(number) == 6 and number.isdigit()
    target = host.url.removesuffix("/screen")
    assert host.locator(f'a[href="{target}"]').count() == 1
    guest = browser.new_page(viewport={"width": 320, "height": 720})
    guest.set_default_timeout(6000)
    guest.goto(base)
    guest.get_by_label("Код бинго").wait_for()
    guest.get_by_label("Логин").wait_for()
    entry = host.locator('a[href="/join"]')
    assert entry.inner_text() == "localhost:5196/join"
    guest.goto(base + "/join")
    field = guest.get_by_label("Код бинго")
    field.wait_for()
    assert guest.locator("input[type=password]").count() == 0
    field.fill("12")
    button = guest.get_by_role("button", name="Присоединиться")
    assert button.is_disabled()
    assert guest.evaluate("document.documentElement.scrollWidth<=innerWidth")
    field.fill("000000")
    button.click()
    guest.get_by_role("alert").wait_for()
    field.fill(number[:3] + " " + number[3:])
    field.press("Enter")
    guest.wait_for_selector(".row")
    assert guest.url == target
    assert guest.context.request.get(base + "/api/events").status == 401
    print("Organizer login, projector, incorrect code, guest entry and QR target verified")
    host.get_by_text("Завершить сессию", exact=True).click()
    host.get_by_text("Сессия завершена", exact=True).wait_for()
    assert guest.context.request.post(base + "/api/join", data={"join_code": number}).status == 404
    browser.close()
