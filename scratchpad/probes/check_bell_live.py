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
    approval('314164',1500,'Дортмунд-2','Чек-лист согласован','Илья'),
    approval('314165',15*1440,'Берёзки','Ждёт согласования','Ольга'),
    approval('314166',95*1440,'Речной','Цена согласована','Илья'),
    approval('314167',250*1440,'Ясный','Расчёт согласован','Анна'),
    approval('314168',440*1440,'Поляна','Ждёт согласования','Михаил')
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
    page.goto(url + "index.html", timeout=30000)
    page.wait_for_function("window._sbProfile && !!_sbUser && !_уведомленияГрузятся")
    page.evaluate(SEED, dark)
    page.evaluate("document.fonts.ready")
    menu = page.locator("#bellMenu")
    items = menu.locator(".item")
    dot = page.locator("#bellDot")
    mode = "dark" if dark else "light"

    def activate(loc):
        loc.tap() if phone else loc.click()

    def tab(index):
        return menu.locator(f'nav [data-do="tab"][data-id="{index}"]')

    def check_bounds(suffix):
        page.mouse.move(1, 1)
        page.wait_for_timeout(250)
        assert menu.evaluate("""m=>{
          const r=m.getBoundingClientRect();
          const sheet=document.querySelector('.page-wrap').getBoundingClientRect();
          const bell=document.querySelector('#bellBtn').getBoundingClientRect();
          const bar=document.querySelector('#headerBtns');
          const right=bar.getBoundingClientRect().right-parseFloat(getComputedStyle(bar).paddingRight);
          if(innerWidth>=900){
            if(Math.abs(bell.right-right)>1 || Math.abs(r.right-bell.right)>1 ||
               Math.abs(r.top-bell.bottom-8)>1) return false;
          }else if(getComputedStyle(document.querySelector('#bellWrap')).order!=='0')return false;
          const nav=m.querySelector('nav');
          if(nav){
            let left=nav.getBoundingClientRect().left;
            for(const tab of nav.querySelectorAll('[data-do="tab"]')){
              const rect=tab.getBoundingClientRect();
              if(Math.abs(rect.left-left)>1)return false;
              left=rect.right+18;
            }
          }
          return r.left>=sheet.left && r.right<=sheet.right &&
            r.left>=12 && r.right<=document.documentElement.clientWidth-12 && r.top>=-1 && r.right<=innerWidth+1 && r.bottom<=innerHeight+1 &&
            [m,...m.querySelectorAll('.scroll,nav,.st-row')].every(x=>x.scrollWidth<=x.clientWidth+1);
        }"""), (width, mode, suffix, menu.bounding_box())

    def shot(suffix):
        check_bounds(suffix)
        page.screenshot(path=SHOTS/f"bell-live-{width}-{mode}{suffix}.png", animations="disabled")

    expect(dot).to_be_visible()
    expect(dot).to_have_text("5")
    activate(page.locator("#bellBtn"))
    expect(menu).to_be_visible()
    expect(menu.locator('[data-do="tab"]')).to_have_count(3)
    expect(items).to_have_count(5)
    shot("")
    period = menu.locator("select#bellPeriod")
    expect(period).to_be_hidden()
    projects = ["Дортмунд-3", "Лесной", "Озёрный", "Сосны", "Магдебург",
                "Дортмунд-2", "Берёзки", "Речной", "Ясный", "Поляна"]
    names = items.locator(".meta > span")
    expect(names).to_have_text(projects[:5])
    activate(tab(1))
    expect(period).to_be_hidden()
    important = ["Дортмунд-3", "Лесной", "Озёрный", "Берёзки", "Поляна"]
    shot("important")
    expect(names).to_have_text(important)
    activate(tab(2))
    expect(period).to_have_value("month")
    counts = {"week": 6, "month": 7, "half": 8, "year": 9, "all": 10}
    assert set(period.locator("option").evaluate_all("xs=>xs.map(x=>x.value)")) == set(counts)
    expect(names).to_have_text(projects[:counts["month"]])
    def check_timestamps():
        assert items.locator("time").evaluate_all("""times=>times.length>0 && times.every(el=>{
          const d=new Date(el.dateTime);
          const clock=d.toLocaleTimeString('ru-RU',{hour:'2-digit',minute:'2-digit'});
          const today=d.toDateString()===new Date().toDateString();
          return el.innerText.split('\\n').at(-1)===clock &&
            el.querySelectorAll('br').length===(today?0:1) && getComputedStyle(el).textAlign==='right';
        })""")
    check_timestamps()
    if width == 390 and dark:
        items.last.scroll_into_view_if_needed()
        shot("time")
    check_bounds("history")
    if width==1440:
        page.evaluate("window.scrollTo(0,500)")
        expect(page.locator("#headerBtns")).to_have_class("sticky")
        check_bounds("sticky")
        page.evaluate("window.scrollTo(0,0)")
        check_bounds("unstuck")
        for resized in (1920, 1140, 1024, 900, 899, 768, 1440):
            page.set_viewport_size({"width": resized, "height": 960})
            check_bounds(f"resize-{resized}")
    if not dark and width in (390, 1440):
        page.mouse.move(1, 1)
        page.screenshot(path=f"/tmp/history-{width}.png", animations="disabled")
    for value, count in counts.items():
        period.select_option(value)
        expect(period).to_have_value(value)
        check_timestamps()
        expect(names).to_have_text(projects[:count])
        expect(dot).to_have_text("5")
        expect(tab(0).locator(".count")).to_have_text("5")
        expect(tab(1).locator(".count")).to_have_text("5")
        assert menu.evaluate("""m=>[m,m.querySelector('.scroll'),m.querySelector('.bar')]
          .every(x=>x.scrollWidth<=x.clientWidth+1)"""), (width, mode, value)
        activate(tab(1))
        expect(period).to_be_hidden()
        expect(names).to_have_text(important)
        activate(tab(0))
        expect(period).to_be_hidden()
        expect(names).to_have_text(projects[:5])
        activate(tab(2))
    # A short final page is available only beyond the one-year cutoff.
    page.evaluate("""() => {
      const at=days=>new Date(Date.now()-days*86400000).toISOString();
      const older={вид:'согласование',согласование:true,чужая:true,своё:false,
        код:'314169',когда:at(600),автор:'Ольга',текст:'Ждёт согласования: <b>Дальний</b>'};
      window.bellRanges=[];
      _архивКолокольчика={uid:_sbUser.id,events:[],sources:[]};
      продолжениеЛенты(_архивКолокольчика,{
        range:async (start,end)=>{bellRanges.push([start,end]);return {data:[older]}}
      },[{at:at(250)},{at:at(440)}],2,'at',(events,rows)=>events.push(...rows));
    }""")
    more = menu.locator('[data-do="older"]')
    period.select_option("year")
    expect(more).to_have_count(0)
    period.select_option("all")
    expect(more).to_have_text("Показать ещё")
    expect(names).to_have_text(projects)
    activate(more)
    expect(names).to_have_text(projects + ["Дальний"])
    expect(more).to_have_count(0)
    expect(items.last.locator(".new")).to_have_count(0)
    assert page.evaluate("bellRanges") == [[2, 3]]
    expect(dot).to_have_text("5")
    expect(tab(0).locator(".count")).to_have_text("5")
    expect(tab(1).locator(".count")).to_have_text("5")
    activate(tab(0))
    expect(names).to_have_text(projects[:5])
    activate(tab(1))
    expect(names).to_have_text(important)
    activate(tab(2))
    period.select_option("all")
    expect(names).to_have_text(projects + ["Дальний"])
    expect(more).to_have_count(0)
    period.select_option("month")
    expect(names).to_have_text(projects[:counts["month"]])
    activate(tab(0))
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
    # Navigation stub never displayed the message. It must still be pending.
    expect(dot).to_have_text("1")
    activate(page.locator("#bellBtn"))
    activate(tab(1))
    expect(items).to_have_count(1)
    expect(items.first).to_contain_text("@Анна")
    activate(tab(0))
    activate(menu.locator(".prefs").first)
    expect(menu.locator(".st-row input:checked")).to_have_count(0)
    switches.evaluate_all("xs => xs.forEach(x => x.click())")
    expect(dot).to_have_text("5")
    activate(menu.locator('[data-do="back"]').first)
    activate(menu.locator('[data-do="read"]').first)
    expect(dot).to_be_hidden()
    expect(items).to_have_count(0)
    activate(menu.locator('[data-do="tab"][data-id="1"]'))
    expect(names).to_have_text(important)
    activate(menu.locator('[data-do="tab"][data-id="2"]'))
    expect(names).to_have_text(projects[:counts["month"]])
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
