"""Проба: под плитным фундаментом обвязка — из фундаментного блока.

Анатолий, 18.12.2026: «Фундаментный блок 200×200×400 … Каркас и КБ, цена не
меняется». Отмечена плита — строка обвязки и на экране, и в массиве опций
(его читают печать, договор, выгрузка) называет блок; цена строки та же;
снятая плита возвращает брус. В каркасе и в клеёном брусе.
"""
import functools, http.server, json, os, pathlib, socketserver, threading, sys
from playwright.sync_api import sync_playwright

КОРЕНЬ = pathlib.Path(os.environ.get("BM_ROOT") or pathlib.Path(__file__).resolve().parent.parent.parent)
ЗДЕСЬ = pathlib.Path(__file__).parent
ЗАГЛУШКА = (ЗДЕСЬ / "stub_sb.js").read_text(encoding="utf-8")
ФИКСТУРА = json.loads((ЗДЕСЬ / "kit_fixture.json").read_text(encoding="utf-8"))
# В общей фикстуре у бруса нет обвязки и плиты — строки как в базе.
_есть = {(о.get("product"), о.get("option_id")) for о in ФИКСТУРА["pricing_options"]}
for _о in (
    {"product": "glulam", "option_id": "kb_bp_fr_3", "section": "foundation", "included": True, "price": None, "sort": 1,
     "name": "Обвязка фундамента — брус непрофилированный 150×200 мм (транспортная влажность)", "formula": None, "status": None},
    {"product": "glulam", "option_id": "kb_f7", "section": "foundation", "included": False, "price": 500000, "sort": 2,
     "name": "Плитный фундамент (мелкозаглублённый), без учёта перепада высот", "formula": None, "status": None},
):
    if (_о["product"], _о["option_id"]) not in _есть:
        ФИКСТУРА["pricing_options"].append(_о)
ЦЕНЫ = ("window.__ТАБЛИЦЫ = Object.assign(window.__ТАБЛИЦЫ || {}, " + json.dumps(ФИКСТУРА, ensure_ascii=False) + ");"
        "window.addEventListener('DOMContentLoaded', () => { window._sbProfile = Object.assign(window._sbProfile || {}, { role: 'manager' }); });")
НАХОДКИ, ОТЧЁТ = [], []
БЛОК = "Обвязка фундамента — фундаментный блок 200×200×400 мм"


def факт(ок, т):
    (ОТЧЁТ if ок else НАХОДКИ).append(т)


class Тихий(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *а):
        pass


СНЯТЬ = """([обв, плита]) => {
  const имя = () => (OPTIONS.find(o => o.id === обв) || {}).name || null;
  const экран = () => { const э = document.querySelector('#lbl_' + обв + ' .opt-name'); return э ? [...э.childNodes].filter(н => н.nodeType === 3).map(н => н.data).join('').trim() : null; };
  const цена = () => { try { return getOptPrice(OPTIONS.find(o => o.id === обв)); } catch (e) { return 'нет'; } };
  const есть = !!OPTIONS.find(o => o.id === плита);
  const р = { есть, до: имя(), ценаДо: цена() };
  if (!есть) return р;
  checkedOptions[плита] = true; calc();
  р.отмечена = !!checkedOptions[плита]; р.с = имя(); р.экранС = экран(); р.ценаС = цена();
  delete checkedOptions[плита]; calc();
  р.после = имя(); р.экранПосле = экран();
  return р; }"""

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
    стр.evaluate("() => { const б = document.getElementById('pricingErrorScreen'); if (б) б.style.display = 'none'; selectProjectOption(0); calc(); }")
    стр.wait_for_timeout(500)

    for тех, обв, плита in (("каркас", "fr1", "f11"), ("брус", "kb_bp_fr_3", "kb_f7")):
        if тех == "брус":
            стр.evaluate("async () => { await switchTech('glulam'); selectProjectOption(0); calc(); }")
            стр.wait_for_timeout(2500)
        р = стр.evaluate(СНЯТЬ, [обв, плита])
        if not р.get("есть") or р.get("до") is None:
            факт(False, f"{тех}: в фикстуре нет строки обвязки или плиты: {р}")
            continue
        факт(р.get("отмечена"), f"{тех}: плита отмечена")
        факт(р.get("с") == БЛОК, f"{тех}: с плитой в массиве опций — блок: {р.get('с')!r}")
        факт(р.get("экранС") == БЛОК, f"{тех}: с плитой на экране — блок: {р.get('экранС')!r}")
        факт(р.get("ценаС") == р.get("ценаДо"), f"{тех}: цена строки та же: {р.get('ценаДо')} → {р.get('ценаС')}")
        факт(р.get("после") == р.get("до") and "брус" in (р.get("после") or ""), f"{тех}: плита снята — снова брус: {р.get('после')!r}")
        факт(р.get("экранПосле") == р.get("до"), f"{тех}: плита снята — на экране снова брус")
    факт(not ошибки, f"ошибок страницы нет: {ошибки[:3]}")
    бр.close()
с.shutdown()

for т in ОТЧЁТ:
    print("    ок ", т)
for т in НАХОДКИ:
    print("  НАХОДКА", т)
if НАХОДКИ:
    sys.exit(1)
print("Чисто: под плитным фундаментом обвязка — фундаментный блок 200×200×400 в каркасе и брусе, цена та же, без плиты снова брус.")
