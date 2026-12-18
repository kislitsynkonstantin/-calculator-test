"""Строка ТЗ в пресете. Локальная сборка и доставка без внешних запросов."""
import os
from playwright.sync_api import sync_playwright
import check_preset_chip as м
import check_preset_approval as па

def проверить(бр, порт):
    бр.on("context", lambda ctx: ctx.route("**/*", lambda r:
        r.continue_() if r.request.url.startswith(f"http://127.0.0.1:{порт}/") else r.abort()))
    стр, ошибки = па.начать(бр, порт, 390, 844, True)
    стр.set_default_timeout(4500)
    код = стр.evaluate("() => {const p=loadAllPresets()[activePresetId];return p.shortCode||p.sharedId}")
    стр.evaluate(па.ДАННЫЕ, код)
    стр.locator("#presetChip .pc-body").click()
    стр.evaluate("() => {_пкВкладка='p'; заполнитьКарточкуЗначка()}")
    к = стр.locator('#presetChipCard [data-act="tz-chat"]')
    for роль in ['manager','editor','admin']:
        па.роль(стр, роль)
        assert к.count() == int(роль == 'admin')
    стр.evaluate("""() => {
      window.failUpload=false;
      подготовитьКартинкиТона=async()=>{};
      данныеТЗ=()=>({имя:'Проба'}); htmlТЗ=()=>'';
      pdfЗаключения=async()=>{await new Promise(r=>setTimeout(r,500));return new Blob(['pdf'])};
      тзDocx=async()=>new Blob(['docx']);
      _sb.storage.from=()=>({upload:async()=>{
        await new Promise(r=>setTimeout(r,650));
        return {error:window.failUpload?new Error('проба'):null}
      }});
    }""")
    снимки = os.getenv('BM_SHOTS','/tmp')
    к.scroll_into_view_if_needed()
    к.screenshot(path=f'{снимки}/tz-idle.png')
    assert к.get_attribute('data-step') == '0'
    for ш in [320,390,768,1440]:
        стр.set_viewport_size({'width':ш,'height':844})
        стр.evaluate('(w)=>document.body.classList.toggle("dark",w<768)', ш)
        стр.wait_for_timeout(300)
        к.scroll_into_view_if_needed()
        assert к.evaluate("""b=>{const r=b.getBoundingClientRect(),s=b.querySelector('.tz-words span');
          return r.left>=0 && r.right<=innerWidth && r.height>=44 && s.scrollWidth<=s.clientWidth+1}""")
        стр.screenshot(path=f'{снимки}/tz-row-{ш}.png')
    стр.set_viewport_size({'width':390,'height':844})
    for сбой in [False,True]:
        стр.evaluate('x=>window.failUpload=x',сбой)
        к.click()
        for шаг in [1,2,0 if сбой else 3,0]:
            стр.wait_for_selector(f'[data-act="tz-chat"][data-step="{шаг}"]',state='attached')
            assert к.is_disabled()==bool(шаг)
            if шаг==3:
                стр.wait_for_timeout(350)
                к.screenshot(path=f'{снимки}/tz-ok.png')
    assert стр.evaluate("window.__тосты.some(t=>t.includes('Не удалось отправить'))")
    assert not ошибки, ошибки

if __name__=='__main__':
    сервер, порт = м.сервер()
    try:
        with sync_playwright() as pw:
            проверить(pw.chromium.launch(executable_path=м.хром()), порт)
    finally:
        сервер.shutdown()
