"""Offline bell integration. BM_CHROMIUM=/usr/bin/chromium python3 -B scratchpad/probes/check_bell_live.py"""
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

import check_preset_chip as chip
from check_capture_fonts import load_fonts

SHOTS = Path(os.environ.get("BM_SHOTS", "/tmp"))
SEED = """dark => {
  applyUiStyle('blank', false);
  document.body.classList.toggle('dark', dark);
  const err = document.querySelector('#pricingErrorScreen');
  if (err) err.style.display='none';
  selectProjectOption(0);
  освежитьУведомления = async () => {};
  const when = minutes => new Date(Date.now() - minutes*60000).toISOString();
  const approval = (code, minutes, name, text, author) => ({
    вид:'согласование', когда:when(minutes), код:code, согласование:true,
    чужая:true, своё:false, автор:author, текст:text+': <b>'+name+'</b>'
  });
  appSettings.notifReadAt=when(90);
  _уведомления = [
    {вид:'упоминание', когда:when(2), код:'314159', сообщение:'11111111-1111-4111-8111-111111111111',
      упоминание:true, чужая:true, автор:'Михаил',
      текст:'Вас отметили в чате пресета <b>Дортмунд-3</b>: «@Анна, проверь, пожалуйста, размеры окон на террасе.»'},
    approval('314160',9,'Лесной','Расчёт вернули с правками','Ольга'),
    approval('314161',17,'Озёрный','Ждёт согласования','Илья'),
    approval('314162',34,'Сосны','Расчёт согласован','Михаил'),
    approval('314163',56,'Магдебург','Цена согласована','Ольга'),
    approval('314164',1500,'Дортмунд-2','Чек-лист согласован','Илья')
  ];
  _уведомленияСобраны=Date.now();
  обновитьТочкуКолокольчика();
}"""


def check(browser, url, width, dark):
    phone = width < 500
    page = browser.new_page(viewport={"width": width, "height": 844 if phone else 960},
                            has_touch=phone, is_mobile=phone, device_scale_factor=2,
                            service_workers="block")
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.set_default_timeout(6000)
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(url) else r.abort())
    load_fonts(page)
    page.add_init_script(chip.ЗАГЛУШКА + "\n" + chip.ТАБЛИЦЫ_JS)
    page.goto(url + "index.html")
    page.wait_for_function("window._sbProfile && !!_sbUser && !_уведомленияГрузятся")
    page.evaluate(SEED, dark)
    page.evaluate("document.fonts.ready")
    menu = page.locator("#bellMenu")
    items = menu.locator(".item")
    dot = page.locator("#bellDot")
    mode = "dark" if dark else "light"

    def activate(loc):
        loc.tap() if phone else loc.click()

    def shot(suffix):
        page.mouse.move(1, 1)
        page.wait_for_timeout(250)
        assert menu.evaluate("""m=>{
          const r=m.getBoundingClientRect();
          return r.left>=-1 && r.top>=-1 && r.right<=innerWidth+1 && r.bottom<=innerHeight+1 &&
            [m,...m.querySelectorAll('.scroll,nav,.st-row')].every(x=>x.scrollWidth<=x.clientWidth+1);
        }"""), (width, mode, suffix, menu.bounding_box())
        page.screenshot(path=SHOTS/f"bell-live-{width}-{mode}{suffix}.png", animations="disabled")

    expect(dot).to_be_visible()
    expect(dot).to_have_text("5")
    activate(page.locator("#bellBtn"))
    expect(menu).to_be_visible()
    expect(menu.locator('[data-do="tab"]')).to_have_count(3)
    expect(items).to_have_count(5)
    shot("")
    activate(menu.locator(".prefs").first)
    switches = menu.locator(".st-row input[data-type]")
    expect(switches).to_have_count(17)
    expect(menu.locator('input[data-type="mention"],input[data-type="упоминание"]')).to_have_count(0)
    expect(menu).to_contain_text("@")
    assert switches.evaluate_all("""xs=>xs.every(x=>{
      const row=x.closest('.st-row'), slider=row.querySelector('.st-toggle-slider');
      return row.offsetHeight>=44 && slider && slider.offsetWidth===38 && slider.offsetHeight===22;
    })""")
    shot("prefs")
    before = switches.first.is_checked()
    activate(menu.locator(".st-row").first)
    assert switches.first.is_checked() != before
    activate(menu.locator('[data-do="back"]').first)
    activate(menu.locator(".prefs").first)
    assert switches.first.is_checked() != before
    switches.first.press("Space")
    assert switches.first.is_checked() == before
    # Only mentions remain when every optional category is disabled.
    switches.evaluate_all("xs => xs.forEach(x => { if (x.checked) x.click(); })")
    expect(dot).to_have_text("1")
    activate(menu.locator('[data-do="back"]').first)
    expect(items).to_have_count(1)
    expect(items.first).to_contain_text("@Анна")
    page.evaluate("() => { открытьУпоминание=(code,id)=>{window.mentionTarget=[code,id]}; }")
    activate(items.first)
    assert page.evaluate("window.mentionTarget") == ["314159", "11111111-1111-4111-8111-111111111111"]
    expect(dot).to_be_hidden()
    activate(page.locator("#bellBtn"))
    activate(menu.locator(".prefs").first)
    expect(menu.locator(".st-row input:checked")).to_have_count(0)
    switches.evaluate_all("xs => xs.forEach(x => x.click())")
    expect(dot).to_have_text("4")
    activate(menu.locator('[data-do="back"]').first)
    activate(menu.locator('[data-do="read"]').first)
    expect(dot).to_be_hidden()
    expect(items).to_have_count(0)
    activate(menu.locator('[data-do="tab"][data-id="1"]'))
    expect(items).to_have_count(2)
    activate(menu.locator('[data-do="tab"][data-id="2"]'))
    expect(items).to_have_count(6)
    assert not errors, errors
    print(width, mode, "OK", flush=True)
    page.close()


def main():
    server, port = chip.сервер()
    try:
        with sync_playwright() as pw:
            chromium = os.environ.get("BM_CHROMIUM") or ("/usr/bin/chromium" if Path("/usr/bin/chromium").is_file() else chip.хром())
            browser = pw.chromium.launch(executable_path=chromium)
            for width in (390, 1440, 320):
                for dark in (True, False):
                    check(browser, f"http://127.0.0.1:{port}/", width, dark)
            browser.close()
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
