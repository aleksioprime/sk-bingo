"""Test the first paint of the local frontend with controlled account responses."""

from playwright.sync_api import sync_playwright

base = "http://localhost:5196"
guest = {"detail": "Войдите в учётную запись"}
organizer = {"login": "test", "display_name": "Организатор", "is_admin": False}

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome", args=["--no-proxy-server"])
    for slow in (False, True):
        for signed in (False, True):
            page = browser.new_page(viewport={"width": 375, "height": 812})
            page.set_default_timeout(5000)
            page.clock.install()
            pending = []
            page.route("**/api/me", lambda route, _request, queue=pending: queue.append(route))
            page.goto(base + ("/profile" if signed else "/login"), wait_until="domcontentloaded")
            page.wait_for_selector("header", state="attached")
            assert not page.locator("body").inner_text().strip()
            assert not page.locator("form, progress, nav.account").count()
            if slow:
                page.clock.fast_forward(700)
                page.get_by_role("progressbar", name="Загрузка страницы").wait_for()
                assert not page.locator("form, nav.account").count()
            pending[0].fulfill(status=200 if signed else 401, json=organizer if signed else guest)
            page.get_by_label("Логин", exact=True).wait_for()
            page.clock.fast_forward(1000)
            assert not page.locator("progress").count()
            assert page.locator(".profile").is_visible() == signed
            page.close()

    page = browser.new_page()
    page.set_default_timeout(5000)
    page.route("**/api/me", lambda route: route.fulfill(status=401, json=guest))
    page.goto(base)
    page.wait_for_url(base + "/login")
    page.get_by_role("heading", name="Вход для организаторов").wait_for()
    page.goto(base + "/join")
    page.get_by_label("Код бинго").wait_for()
    assert not page.locator("progress, nav.account, input[type=password]").count()
    browser.close()
    print("Fast and delayed account checks, guest redirect and participant entry verified")
