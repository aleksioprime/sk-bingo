"""Create an organizer on the local stand and exercise both login roles and guest access."""

import os
from uuid import uuid4

from playwright.sync_api import sync_playwright

base = "http://localhost:5196"
name = "org-" + uuid4().hex[:8]
secret = uuid4().hex
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome", args=["--no-proxy-server"])

    def tab():
        p = browser.new_page(viewport={"width": 360, "height": 812})
        p.set_default_timeout(6000)
        return p

    def login(p, user, password):
        p.goto(base)
        p.get_by_label("Логин").fill(user)
        p.get_by_label("Пароль").fill(password)
        p.get_by_role("button", name="Войти").click()
        p.get_by_role("heading", name="Мои бинго").wait_for()

    def check_menu(p, active, is_admin=False):
        menu = p.locator("nav.account")
        expected = ["Мои бинго", "Управление"]
        if is_admin:
            expected.append("Пользователи")
        assert menu.locator(".links a").all_text_contents() == expected
        assert menu.locator("a[aria-current]").get_attribute("href") == active
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")

    admin = tab()
    login(admin, "admin", os.environ["ADMIN_KEY"])
    check_menu(admin, "/", is_admin=True)
    admin.get_by_role("link", name="Пользователи").click()
    admin.get_by_role("heading", name="Пользователи").wait_for()
    check_menu(admin, "/users", is_admin=True)
    admin.get_by_text("Добавить пользователя").click()
    admin.get_by_label("Логин").fill(name)
    admin.get_by_label("Пароль").fill(secret)
    admin.get_by_text("Создать пользователя").click()
    admin.get_by_role("status").wait_for()
    org = tab()
    login(org, name, secret)
    org.get_by_text("Пока нет бинго").wait_for()
    check_menu(org, "/")
    org.get_by_title("Мой профиль").click()
    org.get_by_role("heading", name="Мой профиль").wait_for()
    check_menu(org, "/profile")
    save = org.get_by_role("button", name="Сохранить", exact=True)
    identity = org.get_by_label("Имя и фамилия")
    assert save.is_disabled() and not org.get_by_label("Логин", exact=True).is_editable()
    for width in (320, 375, 768, 1024, 1440):
        org.set_viewport_size({"width": width, "height": 812})
        buttons = org.locator(".profile form button")
        bounds = "els => els.map(el => [el.offsetTop, el.offsetLeft, el.offsetWidth])"
        before = buttons.evaluate_all(bounds)
        identity.fill("Анна Петрова")
        assert save.is_enabled() and buttons.evaluate_all(bounds) == before
        identity.fill("")
        assert save.is_disabled() and buttons.evaluate_all(bounds) == before
    org.set_viewport_size({"width": 360, "height": 812})
    identity.fill("Анна Петрова")
    save.click()
    org.get_by_text("Данные сохранены").wait_for()
    assert org.get_by_title("Мой профиль").inner_text() == "Анна Петрова"
    org.get_by_role("link", name="На главную").click()
    org.wait_for_url(base + "/")
    org.get_by_title("Мой профиль").click()
    identity.wait_for()
    assert identity.input_value() == "Анна Петрова" and save.is_disabled()
    assert org.evaluate("document.documentElement.scrollWidth<=innerWidth")
    updated = uuid4().hex
    org.get_by_label("Текущий пароль").fill(secret)
    org.get_by_label("Новый пароль", exact=True).fill(updated)
    org.get_by_label("Повторите новый пароль").fill(secret)
    org.get_by_text("Сменить пароль", exact=True).click()
    org.get_by_text("Новые пароли не совпадают.").wait_for()
    org.get_by_label("Повторите новый пароль").fill(updated)
    org.get_by_text("Сменить пароль", exact=True).click()
    org.wait_for_url(base + "/login?changed")
    login(org, name, updated)
    org.get_by_text("Пока нет бинго").wait_for()
    assert org.get_by_text("Пользователи").count() == 0
    org.get_by_role("link", name="Новое бинго").click()
    org.get_by_role("heading", name="Новое бинго").wait_for()
    check_menu(org, "/admin")
    org.get_by_label("Идентификатор бинго").fill(name)
    org.get_by_text("Сохранить бинго").click()
    org.get_by_text("Изменения сохранены · " + name).wait_for()
    check_menu(org, "/admin")
    org.get_by_role("link", name="Мои бинго").click()
    org.locator(".current .start").click()
    org.wait_for_selector(".qr")
    guest = tab()
    guest.goto(org.url.removesuffix("/screen"))
    guest.wait_for_selector(".row")
    guest.goto(org.url)
    guest.get_by_label("Логин").wait_for()
    org.goto(base)
    org.locator(".current .duplicate").click()
    dialog = org.get_by_role("dialog")
    assert dialog.evaluate("d=>d.scrollWidth<=d.clientWidth")
    dialog.get_by_text("Отмена").click()
    org.locator(".current .duplicate").click()
    dialog.get_by_label("Название копии").fill("Другое мероприятие")
    dialog.get_by_role("button", name="Создать копию").click()
    org.get_by_role("heading", name="Другое мероприятие").wait_for()
    org.get_by_text("Сессий пока нет.", exact=False).wait_for()
    assert org.evaluate("document.documentElement.scrollWidth <= innerWidth")
    org.goto(base + "/settings/demo")
    org.get_by_role("heading", name="Бинго недоступно").wait_for()
    assert org.locator("#history, .start").count() == 0
    org.goto(base + "/admin?session=s-unknown")
    org.get_by_role("heading", name="Сессия недоступна").wait_for()
    assert org.locator("#history, .start").count() == 0
    admin.locator(".box").filter(has_text=name).get_by_text("Изменить").click()
    admin.get_by_label("Вход разрешён").uncheck()
    admin.get_by_text("Сохранить", exact=True).click()
    admin.get_by_text("Изменения сохранены · " + name).wait_for()
    org.goto(base)
    org.get_by_label("Логин").wait_for()
    admin.get_by_text("Выйти", exact=True).click()
    admin.wait_for_url(base + "/login")
    admin.get_by_label("Логин").wait_for()
    print("Accounts, ownership, guest, session revocation and logout verified")
    browser.close()
