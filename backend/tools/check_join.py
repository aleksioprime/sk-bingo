"""Verify code and QR entry for a local event created before the migration."""

import os

from playwright.sync_api import sync_playwright

base = "http://localhost:5196"
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome", args=["--no-proxy-server"])
    host = browser.new_context(viewport={"width": 1280, "height": 720}).new_page()
    host.set_default_timeout(6000)
    host.goto(base + "/login")
    assert host.locator("#join-code").count() == 0
    host.get_by_label("Логин").fill("admin")
    host.get_by_label("Пароль").fill(os.environ["ADMIN_KEY"])
    host.get_by_role("button", name="Войти").click()
    host.locator('li:has(a[href="/settings/demo"]) .start').click()
    host.locator("dialog[open], .qr").first.wait_for()
    if host.get_by_role("dialog").is_visible():
        host.get_by_role("dialog").get_by_role("button", name="Запустить сессию").click()
    host.wait_for_selector(".qr")
    number = host.locator(".join-code").inner_text()
    assert len(number) == 6 and number.isdigit()
    target = host.url.removesuffix("/screen")
    assert host.locator(f'a[href="{target}"]').count() == 1
    guest = browser.new_page(viewport={"width": 320, "height": 720})
    guest.set_default_timeout(6000)
    guest.goto(base)
    guest.wait_for_url(base + "/login")
    guest.get_by_label("Логин").wait_for()
    assert guest.locator("#join-code").count() == 0
    entry = host.locator('a[href="/join"]')
    assert entry.inner_text() == "localhost:5196/join"
    guest.locator('a[href="/join"]').click()
    guest.wait_for_url(base + "/join")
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
    assert guest.locator(".player-base a").count() == 0
    assert guest.locator("header a:not(.brand)").count() == 0
    assert guest.get_by_role("link", name="На главную").get_attribute("href") == "/join"
    assert guest.context.request.get(base + "/api/events").status == 401
    cells = host.locator(".board .row button")
    assert cells.count() == guest.locator(".row button").count() == 20
    assert cells.last.evaluate(
        "b=>b.getBoundingClientRect().bottom<=document.querySelector('.dock').getBoundingClientRect().top"
    )
    host.get_by_role("button", name="Увеличить QR-код").click()
    host.locator(".entry .qr").wait_for()
    host.get_by_text("← Всё поле").click()
    guest.evaluate("window.scrollTo(0, 170)")
    assert guest.locator("header").evaluate("h=>h.getBoundingClientRect().top===0")
    at_bottom = "d=>Math.abs(d.getBoundingClientRect().bottom-innerHeight)<1"
    assert guest.locator(".dock").evaluate(at_bottom)
    guest.set_viewport_size({"width": 375, "height": 740})
    guest.locator(".row button").last.click()
    assert guest.locator(".question-nav").evaluate(at_bottom)
    guest.evaluate("window.scrollTo(0,document.documentElement.scrollHeight)")
    assert guest.locator(".question-nav").evaluate(at_bottom)
    assert guest.locator(".opts button").last.evaluate(
        "b=>b.getBoundingClientRect().bottom<=document.querySelector('.player-base').getBoundingClientRect().top"
    )
    organizer = host.context.new_page()
    organizer.set_viewport_size({"width": 375, "height": 740})
    organizer.goto(target)
    organizer.locator(".row button").last.click()
    assert organizer.locator(".player-base a").all_text_contents() == ["Ведущий", "Модерация"]
    for page in [organizer, guest]:
        page.wait_for_function("""() => {
            const base = document.querySelector('.player-base').getBoundingClientRect()
            const dock = document.querySelector('.question-nav').getBoundingClientRect()
            return Math.abs(base.bottom - dock.top) < 1 && Math.abs(dock.bottom - innerHeight) < 1
        }""")
    organizer.goto(base + "/e/s-missing-session/screen")
    organizer.get_by_role("heading", name="Сессия недоступна").wait_for()
    assert organizer.locator("header nav,.host-nav,.join-code").count() == 0
    organizer.get_by_role("link", name="Перейти к моим бинго").click()
    organizer.wait_for_selector(".catalog")
    organizer.close()
    guest.get_by_text("← Всё поле").click()
    guest.locator(".row button").first.click()
    question = guest.locator(".box h3").inner_text()
    cells.nth(12).click()
    assert host.locator(".big").inner_text().startswith("13")
    host.keyboard.press("Escape")
    assert host.locator(".row .done").count() == 1
    cells.nth(3).click()
    host.get_by_text("← Всё поле").click()
    assert host.locator(".row .done").count() == 2
    assert guest.locator(".box h3").inner_text() == question
    host.reload()
    host.locator(".row .done").first.wait_for()
    assert host.locator(".row .done").count() == 2
    for width in [320, 375, 768, 1024, 1280]:
        host.set_viewport_size({"width": width, "height": 720})
        assert host.evaluate("document.documentElement.scrollWidth<=innerWidth")
    host.get_by_role("main").get_by_role("button", name="Завершить сессию").click()
    host.get_by_role("dialog").get_by_text("Отмена").click()
    assert host.locator(".join-code").inner_text() == number
    print("QR, code entry, independent host board and participant, progress and layout verified")
    host.get_by_role("main").get_by_role("button", name="Завершить сессию").click()
    host.get_by_role("dialog").get_by_role("button", name="Завершить сессию").click()
    host.get_by_text("Сессия завершена", exact=True).wait_for()
    assert guest.context.request.post(base + "/api/join", data={"join_code": number}).status == 404
    browser.close()
