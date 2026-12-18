"""Толщина бруса на листе печати и в карточках пресетов (Анатолий, 18.12.2026:
«толщина КБ неверно указывается при просмотре и печати»):
  • брус, средняя толщина — на листе каждого из пяти оформлений сечение
    «160×185 мм», а не «150 мм» утепления каркаса;
  • каркас, средняя толщина — «150 мм», как было;
  • карточки своих и общих пресетов берут подпись той же функцией по технологии
    пресета: брус — сечение, каркас — миллиметры утепления.

    python3 check_glulam_thick_print.py
"""
import functools, http.server, json, os, pathlib, socketserver, threading, sys
from playwright.sync_api import sync_playwright

КОРЕНЬ = pathlib.Path(os.environ.get("BM_ROOT") or pathlib.Path(__file__).resolve().parent.parent.parent)
ЗДЕСЬ = pathlib.Path(__file__).parent
ЗАГЛУШКА = (ЗДЕСЬ / "stub_sb.js").read_text(encoding="utf-8")
ФИКСТУРА = (ЗДЕСЬ / "kit_fixture.json").read_text(encoding="utf-8")
ЦЕНЫ = ("window.__ТАБЛИЦЫ = Object.assign(window.__ТАБЛИЦЫ || {}, " + ФИКСТУРА + ");"
        "window.addEventListener('DOMContentLoaded', () => { window._sbProfile = Object.assign(window._sbProfile || {}, { role: 'admin' }); });")
НАХОДКИ, ОТЧЁТ = [], []
СТИЛИ = ["architect", "blank", "modern", "cards", "luxury"]


def факт(ок, т):
    (ОТЧЁТ if ок else НАХОДКИ).append(т)


class Тихий(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *а):
        pass


ЛИСТ = """(стили) => { selectProjectOption(0); currentThickness = 1; calc();
  const р = {};
  for (const с of стили) { printStyle = с; try { собратьЛистПечати(); } catch (e) { р[с] = 'ОШИБКА ' + e.message; continue; }
    р[с] = (document.getElementById('printDoc').textContent || '').replace(/\\s+/g, ' '); }
  return р; }"""
КАРТОЧКИ = """() => ({ есть: typeof подписьТолщины === 'function',
  брус: typeof подписьТолщины === 'function' ? подписьТолщины('glulam', 1) : null,
  каркас: typeof подписьТолщины === 'function' ? подписьТолщины('frame', 1) : null })"""

socketserver.TCPServer.allow_reuse_address = True
с = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Тихий, directory=str(КОРЕНЬ)))
threading.Thread(target=с.serve_forever, daemon=True).start()
хром = os.environ.get("BM_CHROMIUM") or str(sorted(pathlib.Path("/opt/pw-browsers").glob("chromium-*/chrome-linux*/chrome"))[-1])

with sync_playwright() as pw:
    бр = pw.chromium.launch(executable_path=хром, args=["--no-sandbox"])
    стр = бр.new_page(viewport={"width": 1440, "height": 1000})
    ошибки = []
    стр.on("pageerror", lambda e: ошибки.append(str(e)))
    стр.route("**/fonts.googleapis.com/**", lambda r: r.abort())
    стр.add_init_script(ЗАГЛУШКА)
    стр.add_init_script(ЦЕНЫ)
    стр.goto(f"http://127.0.0.1:{с.server_address[1]}/index.html", wait_until="load")
    стр.wait_for_timeout(2500)
    стр.evaluate("() => { const б = document.getElementById('pricingErrorScreen'); if (б) б.style.display = 'none'; }")
    р = стр.evaluate(ЛИСТ, СТИЛИ)
    for ст in СТИЛИ:
        факт("150 мм" in р[ст], f"каркас, лист «{ст}»: «150 мм» на месте")
    стр.evaluate("async () => { await switchTech('glulam'); }")
    стр.wait_for_timeout(2500)
    тех = стр.evaluate("() => currentTech")
    факт(тех == "glulam", f"технология переключена на брус: {тех}")
    р = стр.evaluate(ЛИСТ, СТИЛИ)
    for ст in СТИЛИ:
        т = р[ст]
        факт("160×185 мм" in т and "150 мм" not in т, f"брус, лист «{ст}»: сечение «160×185 мм», «150 мм» нет" + ("" if "160×185 мм" in т else f" — {т[:300]}"))
    к = стр.evaluate(КАРТОЧКИ)
    факт(к["брус"] == "160×185 мм" and к["каркас"] == "150 мм", f"подпись карточки: брус {к['брус']!r}, каркас {к['каркас']!r}")
    исх = (КОРЕНЬ / "index.html").read_text(encoding="utf-8")
    вызовы = исх.count("подписьТолщины(техПресета(")
    факт(вызовы >= 5, f"карточки своих и общих пресетов берут подпись по технологии пресета: {вызовы} мест из 5")
    факт(not ошибки, f"ошибок страницы нет: {ошибки}")
    бр.close()

for т in ОТЧЁТ:
    print("    ок ", т)
for т in НАХОДКИ:
    print("  НАХОДКА", т)
if НАХОДКИ:
    print(f"Находок: {len(НАХОДКИ)}")
    sys.exit(1)
print("Чисто: брус печатается сечением «160×185 мм» во всех пяти оформлениях, каркас — «150 мм»; карточки пресетов подписаны по технологии пресета.")
