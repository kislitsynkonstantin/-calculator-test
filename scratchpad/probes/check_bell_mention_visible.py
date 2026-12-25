"""Verify that only viewing the actual mention clears Important. Offline fixtures."""
from playwright.sync_api import sync_playwright
import check_chat_mentions as mentions
import check_preset_chat as chat
import check_preset_chip as chip


def check(browser, port, width, via_bell):
    url = f"http://127.0.0.1:{port}/"
    page = browser.new_page(viewport={"width":width,"height":900})
    errors = []
    page.on("pageerror",lambda exc: errors.append(str(exc)))
    page.set_default_timeout(10000)
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(url) else r.abort())
    page.add_init_script(chip.ЗАГЛУШКА + "\n" + chip.ТАБЛИЦЫ_JS)
    page.goto(url + "index.html")
    page.wait_for_function("window._sbProfile && !!_sbUser && !_уведомленияГрузятся")
    page.evaluate("""() => {
      document.getElementById('pricingErrorScreen')?.remove();
      applyUiStyle('blank',false);
      selectProjectOption(0);
      saveAllPresets({mention:{id:'mention',shortCode:'314159',state:collectState(),name:'Проба',savedAt:new Date().toISOString()}});
      loadPreset('mention');
    }""")
    page.wait_for_function("activePresetId==='mention' && !_идётВосстановление")
    code = page.evaluate("() => loadAllPresets()[activePresetId].shortCode")
    assert code
    page.evaluate(mentions.ДАННЫЕ, code)
    page.evaluate("""async () => {
        освежитьУведомления = async () => {};
        _уведомления=[];
        await уведомленияУпоминаний(_уведомления);
        _уведомленияСобраны=Date.now();
        обновитьТочкуКолокольчика();
    }""")
    target = page.locator("#pcChm-" + mentions.ОТМЕТИЛИ_МЕНЯ)
    if via_bell:
        page.locator("#bellBtn").click()
        page.locator('#bellMenu nav [data-id="1"]').click()
        page.locator('#bellMenu .item').filter(has_text="фундамент").first.click()
    else:
        chat.открыть(page)
        chat.вкладка(page, "m")
        target.wait_for()
        page.wait_for_timeout(500)
        assert not page.evaluate("appSettings.testBell?.seen?.length")
        target.scroll_into_view_if_needed()
    page.wait_for_function("id=>appSettings.testBell?.seen.some(k=>k.includes(id))",
                           arg=mentions.ОТМЕТИЛИ_МЕНЯ)
    page.evaluate("() => переключитьУведомления()")
    page.locator('#bellMenu nav [data-id="1"]').click()
    assert page.locator('#bellMenu .item').count() == 0
    assert not errors, errors
    print(width, "bell" if via_bell else "scroll", "OK", flush=True)
    page.close()


if __name__ == "__main__":
    server, port = chip.сервер()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=chip.хром())
            check(browser, port, 390, False)
            check(browser, port, 390, True)
            check(browser, port, 1440, False)
            check(browser, port, 1440, True)
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
