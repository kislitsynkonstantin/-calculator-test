"""Печать статьи о выпуске в PDF (Константин, 18.12.2026: «ко всем журналам
выпуска добавь иконку печать… Сейчас если нажимаешь печать, пустой лист»).

    python3 check_release_print.py
"""
import functools, http.server, os, pathlib, socketserver, threading, sys, json
from playwright.sync_api import sync_playwright
П=pathlib.Path(__file__).resolve().parent
КОРЕНЬ=pathlib.Path(os.environ.get('BM_ROOT') or П.parent.parent)
НАХ,ОТЧ=[],[]
def факт(ок,т): (ОТЧ if ок else НАХ).append(т)
З=(П/'stub_sb.js').read_text(); Ф=(П/'kit_fixture.json').read_text()
Ц="window.__ТАБЛИЦЫ=Object.assign(window.__ТАБЛИЦЫ||{},"+Ф+");"
CSS='''*{box-sizing:border-box;margin:0;padding:0}
body{background:#f0f6f6;font-family:Geologica,system-ui,sans-serif;--mn-rule:#d4e4e5;--mn-card:#fff;--mn-acc-ink:#1e6c72;--mn-acc2:#2a8f97;--mn-acc3:#3db0ba}
.layout{display:flex;min-height:100vh}.sb{width:220px;flex-shrink:0;position:sticky;top:0;height:100vh;background:#1e6c72}
.main{flex:1;min-width:0;max-width:880px;padding:46px 56px 92px}
.topbar{display:flex;align-items:center;justify-content:space-between;gap:10px;margin:0 0 14px}
.toc-btn,.toc-panel,.toc-fon,.toc-clip,.back .ls{display:none}
@media (max-width:720px){.sb{display:none}.main{padding:22px 16px 92px}.topbar{margin-bottom:18px;padding-right:46px}
.topbar .back,.topbar .toc-btn{position:relative;display:inline-flex;align-items:center;gap:8px;height:40px;margin:0;padding:0 16px;border:1.5px solid var(--mn-rule);border-radius:20px;background:var(--mn-card);font:inherit;font-size:.8rem;font-weight:600;color:var(--mn-acc-ink);cursor:pointer;width:auto;white-space:nowrap}.back .lf{display:none}.back .ls{display:inline}}
.back{display:flex;width:max-content;align-items:center;gap:6px;margin:0 0 14px;padding:6px 0;background:none;border:0;font:inherit;font-size:.78rem;font-weight:600;color:var(--mn-acc-ink);cursor:pointer}
h1{font-size:1.4rem;margin:0 0 10px}.it{padding:20px 14px}.shots{display:flex;margin-top:18px}figure{flex:1 1 360px}figure img{display:block;width:100%;height:auto}
.tb-r{display:flex;align-items:center;gap:8px;margin-left:auto}
.pr-btn{position:relative;display:inline-flex;align-items:center;justify-content:center;flex:none;width:36px;height:36px;padding:0;border:1.5px solid var(--mn-rule);border-radius:50%;background:var(--mn-card);color:var(--mn-acc-ink);cursor:pointer}
@media (max-width:720px){.pr-btn{width:40px;height:40px}}
@media print{@page{margin:14mm 14mm 16mm}html,body{background:#fff!important}.sb,.toc-clip,.toc-fon,.toc-panel,.topbar{display:none!important}.layout{display:block!important}.main{margin:0!important;padding:0!important;max-width:none!important;width:auto!important}.it,figure{break-inside:avoid}img{max-width:100%!important;height:auto!important}}'''
BTN='<span class="tb-r"><button class="pr-btn" type="button" title="Сохранить в PDF" onclick="печатьСтатьи()"><svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9V3h12v6"/><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><path d="M6 14h12v7H6z"/></svg></button><button class="toc-btn" id="tocBtn" type="button">Оглавление</button></span>'
DOC=f'''<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Версия 2.5.20 — что нового</title><style>{CSS}</style></head><body><div class="layout"><nav class="sb"></nav><main class="main">
<div class="topbar"><button class="back" type="button"><span class="lf">Журнал обновлений</span><span class="ls">К журналу</span></button>{BTN}</div>
<h1>Версия 2.5.20 — что нового</h1><div class="it"><h3>1.1 Плитный фундамент</h3><p>Текст пункта.</p><div class="shots"><figure style="max-width:390px"><img src="assets/releases/2.5.20/slab.webp" width="780" height="1184"></figure></div></div>
</main></div><script>document.querySelector('h1').insertAdjacentHTML('beforeend','<span id=x>!</span>');
function печатьСтатьи(){{try{{if(window.parent!==window&&typeof window.parent.печатьСтатьиВыпуска==='function'){{window.parent.печатьСтатьиВыпуска(document);return;}}}}catch(e){{}}window.print();}}</script></body></html>'''
class Т(http.server.SimpleHTTPRequestHandler):
    def log_message(s,*a): pass
socketserver.TCPServer.allow_reuse_address=True
с=socketserver.TCPServer(("127.0.0.1",0),functools.partial(Т,directory=str(КОРЕНЬ)))
threading.Thread(target=с.serve_forever,daemon=True).start()
with sync_playwright() as pw:
    б=pw.chromium.launch(executable_path=os.environ.get('BM_CHROMIUM') or str(sorted(pathlib.Path('/opt/pw-browsers').glob('chromium-*/chrome-linux*/chrome'))[-1]),args=['--no-sandbox'])
    for w in (1440,390):
        к=б.new_context(viewport={'width':w,'height':800},device_scale_factor=1)
        p=к.new_page(); p.add_init_script(З); p.add_init_script(Ц)
        p.goto(f"http://127.0.0.1:{с.server_address[1]}/index.html"); p.wait_for_timeout(2500)
        p.evaluate("(d)=>{const f=document.createElement('iframe');f.id='tf';f.style.cssText='position:fixed;inset:0;width:100%;height:100%;z-index:99999;border:0;background:#fff';f.srcdoc=d;document.body.appendChild(f);}", DOC)
        p.wait_for_timeout(800)
        fr=p.frame_locator('#tf')
        bb=fr.locator('.pr-btn').bounding_box()
        факт(bb and bb['width']>=36 and bb['x']+bb['width']<=w, f"{w}: кнопка печати на экране: {bb}")
        есть=p.evaluate("()=>typeof печатьСтатьиВыпуска==='function'")
        факт(есть, f"{w}: у калькулятора есть печатьСтатьиВыпуска")
        if not есть: к.close(); continue
        with к.expect_page(timeout=5000) as нов:
            fr.locator('.pr-btn').click()
        н=нов.value; н.wait_for_timeout(1200)
        info=н.evaluate("()=>({scripts:document.scripts.length, base:!!document.querySelector('base'), img:[...document.images].map(i=>i.naturalWidth), x:document.querySelectorAll('#x').length, top:getComputedStyle(document.querySelector('.topbar')).display})")
        факт(info['scripts']==0 and info['base'] and info['img']==[780] and info['x']==1, f"{w}: статья в своей вкладке — без сценариев, с base, снимок загружен, номера не задвоены: {info}")
        н.emulate_media(media='print')
        факт(н.evaluate("()=>getComputedStyle(document.querySelector('.topbar')).display")=='none', f"{w}: в печати ряда кнопок нет")
        к.close()
    б.close()

for т in ОТЧ: print("    ок ",т)
for т in НАХ: print("  НАХОДКА",т)
if НАХ: print(f"Находок: {len(НАХ)}"); sys.exit(1)
print("Чисто: кнопка печати статьи выпуска открывает статью своей вкладкой без меню и сценариев, со снимками — на 1440 и 390.")
