"""Фильтр журнала на двух устройствах. Запросы к Supabase заменены локальными таблицами."""
import json
from playwright.sync_api import sync_playwright
import check_preset_chip as fixture


def check(browser, port, profile=None):
    page = browser.new_page(viewport={"width":390, "height":844}, has_touch=True)
    url = f"http://127.0.0.1:{port}/"
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(url) else r.abort())
    page.add_init_script(fixture.ЗАГЛУШКА + "\n" + fixture.ТАБЛИЦЫ_JS +
        "\n;window.__ТАБЛИЦЫ.profiles[0].app_settings=" + json.dumps(profile or {}) + ";")
    page.set_default_timeout(6000)
    page.goto(url)
    page.wait_for_function("window._sbProfile && !!_sbUser")
    page.evaluate("""()=>{
      window.__ТАБЛИЦЫ.events=['print','preset_opened','contract_printed'].map((event_type,id)=>
        ({event_type,id,user_id:_sbUser.id,created_at:new Date().toISOString(),details:{}}));
      openActionLog()
    }""")
    page.wait_for_function("!_alГружу")
    if profile:
        assert page.evaluate("_alПериод") == "30"
        assert page.evaluate("alTypes()") == ["print"]
        assert page.locator("#alFeed .al-row").count() == 1
        assert page.evaluate("()=>{_sbUser.id='другой';return alTypes().length===alKeys.length}")
        return
    assert page.evaluate("()=>{const keys=AL_ГРУППЫ.flatMap(g=>g[1]);return new Set(keys).size===keys.length && alKeys.every(k=>keys.includes(k))}")
    page.click("#alTypesBtn")
    page.click('#alTypesMenu [data-set="none"]')
    assert not page.evaluate("alTypes()")
    page.click('#alTypesMenu [data-group="1"]')
    assert page.locator("#alFeed .al-row").count() == 2
    page.click('#alTypesMenu [data-set="none"]')
    page.locator(".alt-expand").nth(1).click()
    page.click('#alTypesMenu [data-key="print"]')
    page.click('#alTypesMenu [data-set="done"]')
    page.wait_for_timeout(600)
    page.wait_for_function("!_alГружу")
    page.locator("#alPins .al-chip", has_text="30 дней").first.click()
    page.wait_for_function("!_alГружу && _alПериод==='30'")
    assert page.locator("#alFeed .al-row").count() == 1
    saved = page.evaluate("async()=>{await settingsWrite;return window.__ТАБЛИЦЫ.profiles[0].app_settings}")
    assert saved["alEventTypes"]["keys"] == ["print"]
    page.close()
    return saved


if __name__ == "__main__":
    server, port = fixture.сервер()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=fixture.хром(), args=["--no-sandbox"])
            check(browser, port, check(browser, port))
            browser.close()
            print("OK")
    finally:
        server.shutdown()
