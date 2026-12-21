"""Non-destructive smoke test. Use --submit only on a test event."""

import sys

from playwright.sync_api import sync_playwright

url = sys.argv[1]
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome")
    page = browser.new_page(viewport={"width": 375, "height": 812})
    page.set_default_timeout(6000)
    page.on("pageerror", lambda e: print("ERROR", e))
    page.goto(url)
    page.wait_for_selector(".row")
    assert page.locator(".row button").count() == 20
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.locator(".primary").first.click()
    for i in range(20):
        page.locator(".opts button").nth(1 if i >= 16 else 0).click()
    page.locator("textarea").fill("Личная запись")
    page.locator(".chips button").nth(2).click()
    page.get_by_text("Посмотреть портрет до отправки").click()
    page.wait_for_selector("#pic")
    assert page.locator("#pic").evaluate("img=>img.naturalWidth===1080 && img.naturalHeight===1920")
    page.locator("input[type=checkbox]").check()
    page.locator("select").first.select_option(index=0)
    page.get_by_text("К отправке ответов").click()
    if "--submit" in sys.argv:
        with page.expect_request("**/vote") as sent:
            page.get_by_text("Отправить и увидеть портрет").click()
        payload = sent.value.post_data_json
        assert (
            set(payload) == {"phrase", "token", "answers", "revision"}
            and len(payload["answers"]) == 16
        )
        page.wait_for_selector("#download")
        page.reload()
        page.get_by_text("Ответы приняты").wait_for()
        page.get_by_text("Облако", exact=True).click()
        page.wait_for_selector(".cloud")
    page.goto(url + "/screen")
    page.wait_for_selector(".qr")
    page.keyboard.press("ArrowRight")
    page.wait_for_selector(".big")
    print("Bingo, portrait and projector OK")
    browser.close()
