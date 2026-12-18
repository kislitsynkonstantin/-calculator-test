"""Плоская кровля проекта — покрытие «наплавляемая ТехноНИКОЛЬ» вместо
металлочерепицы (Анатолий, 18.12.2026), каркас и клеёный брус:
  • проект стал плоским — наплавляемая отмечена, металлочерепица и планки
    сняты, итог вырос ровно на цену покрытия;
  • форма снова скатная — покрытие снято, металлочерепица и планки на месте,
    итог прежний;
  • другое покрытие уже отмечено — правило его не трогает.

    python3 check_flat_roof.py
"""
import functools, http.server, json, os, pathlib, socketserver, threading, sys
from playwright.sync_api import sync_playwright

КОРЕНЬ = pathlib.Path(os.environ.get("BM_ROOT") or pathlib.Path(__file__).resolve().parent.parent.parent)
ЗДЕСЬ = pathlib.Path(__file__).parent
ЗАГЛУШКА = (ЗДЕСЬ / "stub_sb.js").read_text(encoding="utf-8")
ФИКСТУРА = json.loads((ЗДЕСЬ / "kit_fixture.json").read_text(encoding="utf-8"))
СТРОКИ = [
    ("frame", "r3", "roof", True, None, None, 94, None, "Карнизная, ветровая планки из металла (в цвет кровли)"),
    ("frame", "r15", "roof", False, None, {"coef": 1030, "mult": 1.05, "areaSrc": "roof", "defaultMargin": 0.3}, 105, None, "Замена плоской наплавляемой кровли на ПВХ"),
    ("frame", "r17", "roof", False, None, {"coef": 700, "mult": 1.1, "areaSrc": "roof", "defaultMargin": 0.35}, 107, None, "Материал кровельного покрытия — наплавляемая ТехноНИКОЛЬ"),
    ("frame", "r20", "roof", False, None, {"coef": 3700, "mult": 1.1, "areaSrc": "roof", "defaultMargin": 0.25}, 110, None, "Материал кровельного покрытия — двойной стоячий фальц"),
    ("glulam", "kb_bp_ex_1", "exterior", True, None, None, 300, None, "Карнизная, ветровая планки из металла (в цвет кровли)"),
    ("glulam", "kb_bp_rf_1", "roof", True, None, None, 500, None, "Материал кровельного покрытия — глянцевая металлочерепица GrandLine 0,5 мм"),
    ("glulam", "kb_r11", "roof", False, None, None, 650, "r15", "Замена плоской наплавляемой кровли на ПВХ"),
    ("glulam", "kb_r13", "roof", False, None, None, 670, "r17", "Материал кровельного покрытия — наплавляемая технониколь"),
    ("glulam", "kb_r16", "roof", False, None, None, 700, "r20", "Материал кровельного покрытия — двойной стоячий фальц"),
]
_есть = {(о.get("product"), о.get("option_id")) for о in ФИКСТУРА["pricing_options"]}
for пр, ид, раз, вкл, цена, ф, сорт, общая, имя in СТРОКИ:
    if (пр, ид) not in _есть:
        ФИКСТУРА["pricing_options"].append({"product": пр, "option_id": ид, "section": раз, "included": вкл, "price": цена,
            "sort": сорт, "name": имя, "formula": ф, "status": "formula" if ф else None, "shared_option": общая})
ЦЕНЫ = ("window.__ТАБЛИЦЫ = Object.assign(window.__ТАБЛИЦЫ || {}, " + json.dumps(ФИКСТУРА, ensure_ascii=False) + ");"
        "window.addEventListener('DOMContentLoaded', () => { window._sbProfile = Object.assign(window._sbProfile || {}, { role: 'manager' }); });")
НАХОДКИ, ОТЧЁТ = [], []


def факт(ок, т):
    (ОТЧЁТ if ок else НАХОДКИ).append(т)


class Тихий(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *а):
        pass


ПРОГОН = """([нап, чер, план, фальц, скат]) => {
  const с = () => ({ нап: !!checkedOptions[нап], чер: !!checkedOptions[чер], план: !!checkedOptions[план],
    фальц: !!checkedOptions[фальц], итог: Math.round(_currentTotal) });
  selectProjectOption(0); calc();
  const до = с();
  selectedProject[5] = 'плоская'; calc();
  const плоск = с();
  const цена = Math.round(getOptPrice(getOpt(нап)) || 0);
  selectedProject[5] = скат; calc();
  const назад = с();
  // Другое покрытие уже стоит — правило его не трогает.
  toggleOpt(фальц);
  const сФальцем = с();
  selectedProject[5] = 'плоская'; calc();
  const фальцПлоск = с();
  selectedProject[5] = скат; calc();
  if (checkedOptions[фальц]) toggleOpt(фальц);
  // Сохранённый расчёт остаётся каким сохранён.
  activePresetId = 'проба'; selectedProject[5] = 'плоская'; calc();
  const сохранён = с();
  activePresetId = null; selectedProject[5] = скат; calc();
  return { до, плоск, цена, назад, сФальцем, фальцПлоск, сохранён }; }"""

socketserver.TCPServer.allow_reuse_address = True
с = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Тихий, directory=str(КОРЕНЬ)))
threading.Thread(target=с.serve_forever, daemon=True).start()
хром = os.environ.get("BM_CHROMIUM") or str(sorted(pathlib.Path("/opt/pw-browsers").glob("chromium-*/chrome-linux*/chrome"))[-1])
руб = lambda ч: f"{round(ч):,}".replace(",", " ")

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
    for тех, ид in (("каркас", ["r17", "r1", "r3", "r20", "двус-ая"]), ("брус", ["kb_r13", "kb_bp_rf_1", "kb_bp_ex_1", "kb_r16", "двус-ая"])):
        if тех == "брус":
            стр.evaluate("async () => { await switchTech('glulam'); }")
            стр.wait_for_timeout(2500)
        р = стр.evaluate(ПРОГОН, ид)
        до, пл, наз = р["до"], р["плоск"], р["назад"]
        факт(not до["нап"] and до["чер"] and до["план"], f"{тех}: скатный проект — металлочерепица и планки, наплавляемой нет: {до}")
        факт(пл["нап"] and not пл["чер"] and not пл["план"], f"{тех}: плоский проект — наплавляемая вместо металлочерепицы, планок нет: {пл}")
        факт(р["цена"] > 0 and пл["итог"] - до["итог"] == р["цена"], f"{тех}: итог вырос на цену покрытия: {руб(до['итог'])} → {руб(пл['итог'])}, покрытие {руб(р['цена'])}")
        факт(наз == до, f"{тех}: форма снова скатная — всё как было: {наз}")
        факт(р["сФальцем"]["фальц"] and р["фальцПлоск"]["фальц"] and not р["фальцПлоск"]["нап"],
             f"{тех}: отмеченный фальц правило не трогает: {р['фальцПлоск']}")
        факт(not р["сохранён"]["нап"] and р["сохранён"]["чер"], f"{тех}: в сохранённом расчёте правило покрытие не ставит: {р['сохранён']}")
    факт(not ошибки, f"ошибок страницы нет: {ошибки}")
    бр.close()

for т in ОТЧЁТ:
    print("    ок ", т)
for т in НАХОДКИ:
    print("  НАХОДКА", т)
if НАХОДКИ:
    print(f"Находок: {len(НАХОДКИ)}")
    sys.exit(1)
print("Чисто: плоская кровля проекта — наплавляемая ТехноНИКОЛЬ вместо металлочерепицы и без планок, скатная — всё как было, отмеченное покрытие не трогается. Каркас и брус.")
