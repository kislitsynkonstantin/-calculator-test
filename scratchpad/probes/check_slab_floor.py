"""Проба: плитный фундамент — пол без лаг, утепление пола пеноплексом.

Анатолий, 18.12.2026: «Когда фундамент ПЛИТА — в каркасе черновой пол, лаги,
антисептирование УБИРАЕМ. В разделе утепление добавить утепление пола
пеноплекс 150 мм»; ответы: цена прежняя, опции оставить только для потолка,
клеёный брус так же.

Держит, в каркасе и в клеёном брусе:
  • без плиты лаги, черновой пол и антисептирование отмечены и видны, строки
    пеноплекса не видно, утепление — «пола и потолка»;
  • отмеченная плита снимает и прячет три строки, ставит и показывает
    пеноплекс, утепление и опции 200/250 называет утеплением потолка;
  • итог меняется ровно на цену самой плиты: базовые строки цены не несут;
  • снятая плита возвращает всё как было.
"""
import functools, http.server, json, os, pathlib, socketserver, threading, sys
from playwright.sync_api import sync_playwright

КОРЕНЬ = pathlib.Path(os.environ.get("BM_ROOT") or pathlib.Path(__file__).resolve().parent.parent.parent)
ЗДЕСЬ = pathlib.Path(__file__).parent
ЗАГЛУШКА = (ЗДЕСЬ / "stub_sb.js").read_text(encoding="utf-8")
ФИКСТУРА = json.loads((ЗДЕСЬ / "kit_fixture.json").read_text(encoding="utf-8"))
# Строки как в базе на 18.12.2026 — в общей фикстуре их нет.
СТРОКИ = [
    ("frame", "f11", "foundation", False, 480000, 11, "Плитный фундамент (мелкозаглублённый), без учёта перепада высот"),
    ("frame", "fr1", "frame", True, None, 12, "Одинарная обвязка фундамента — брус непрофилированный 150×200 мм (транспортная влажность)"),
    ("frame", "fr2", "frame", True, None, 13, "Лаги пола — строганная доска камерной сушки 45×145 мм с шагом 580 мм"),
    ("frame", "fr3", "frame", True, None, 14, "Черновой пол — обрезная доска 40×90 мм (транспортная влажность)"),
    ("frame", "fr4", "frame", True, None, 15, "Антисептирование — обработка обвязки и лаг пола"),
    ("frame", "in3", "insulation", True, None, 32, "Утепление пола и потолка — 150 мм"),
    ("frame", "in6", "insulation", False, 159398, 35, "Утепление пола и потолка — 200 мм"),
    ("frame", "in7", "insulation", False, 298229, 36, "Утепление пола и потолка — 250 мм (перекрёстное утепление)"),
    ("glulam", "kb_f7", "foundation", False, 500000, 90, "Плитный фундамент (мелкозаглублённый), без учёта перепада высот"),
    ("glulam", "kb_bp_fr_3", "frame", True, None, 120, "Обвязка фундамента — брус непрофилированный 150×200 мм (транспортная влажность)"),
    ("glulam", "kb_bp_fr_4", "frame", True, None, 130, "Лаги пола — сухая строганная доска камерной сушки 45×145 мм"),
    ("glulam", "kb_bp_fr_5", "frame", True, None, 140, "Черновой пол — брусок 40×90 мм"),
    ("glulam", "kb_bp_fr_8", "frame", True, None, 170, "Антисептирование — обработка обвязки и лаг пола"),
    ("glulam", "kb_bp_in_3", "insulation", True, None, 250, "Утепление пола и перекрытий — 150 мм"),
    ("glulam", "kb_in1", "insulation", False, 120000, 270, "Утепление пола и потолка 200 мм вместо 150 мм с изменением конструктива (лаги из доски 45×195 мм)"),
]
_есть = {(о.get("product"), о.get("option_id")) for о in ФИКСТУРА["pricing_options"]}
for пр, ид, раз, вкл, цена, сорт, имя in СТРОКИ:
    if (пр, ид) not in _есть:
        ФИКСТУРА["pricing_options"].append({"product": пр, "option_id": ид, "section": раз, "included": вкл, "price": цена,
                                            "sort": сорт, "name": имя, "formula": None, "status": None})
ЦЕНЫ = ("window.__ТАБЛИЦЫ = Object.assign(window.__ТАБЛИЦЫ || {}, " + json.dumps(ФИКСТУРА, ensure_ascii=False) + ");"
        "window.addEventListener('DOMContentLoaded', () => { window._sbProfile = Object.assign(window._sbProfile || {}, { role: 'manager' }); });")
НАХОДКИ, ОТЧЁТ = [], []


def факт(ок, т):
    (ОТЧЁТ if ок else НАХОДКИ).append(т)


class Тихий(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *а):
        pass


СНЯТЬ = """([плита, снять, утепл]) => {
  const видна = ид => { const л = document.getElementById('lbl_' + ид); return !!л && getComputedStyle(л).display !== 'none'; };
  const имя = ид => (OPTIONS.find(o => o.id === ид) || {}).name || null;
  const снимок = () => ({ снять: снять.map(ид => [!!checkedOptions[ид], видна(ид)]),
    пено: [!!checkedOptions['slab_xps'], видна('slab_xps'), !!OPTIONS.find(o => o.id === 'slab_xps')],
    имена: утепл.map(имя), итог: _currentTotal });
  const есть = !!OPTIONS.find(o => o.id === плита) && снять.every(ид => OPTIONS.find(o => o.id === ид));
  if (!есть) return { есть };
  const до = снимок();
  const цена = getOptPrice(OPTIONS.find(o => o.id === плита)) || 0;
  toggleOpt(плита); calc();
  const с = снимок();
  toggleOpt(плита); calc();
  const после = снимок();
  return { есть, до, с, после, цена, отмечена: с.итог !== до.итог || цена === 0 }; }"""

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
    for тех, плита, снять, утепл, потолок in (
        ("каркас", "f11", ["fr2", "fr3", "fr4"], ["in3", "in6", "in7"],
         ["Утепление потолка — 150 мм", "Утепление потолка — 200 мм", "Утепление потолка — 250 мм (перекрёстное утепление)"]),
        ("брус", "kb_f7", ["kb_bp_fr_4", "kb_bp_fr_5", "kb_bp_fr_8"], ["kb_bp_in_3", "kb_in1"],
         ["Утепление перекрытий — 150 мм", "Утепление потолка 200 мм вместо 150 мм с изменением конструктива (лаги из доски 45×195 мм)"]),
    ):
        if тех == "брус":
            стр.evaluate("async () => { await switchTech('glulam'); selectProjectOption(0); calc(); }")
            стр.wait_for_timeout(2500)
        р = стр.evaluate(СНЯТЬ, [плита, снять, утепл])
        if not р.get("есть"):
            факт(False, f"{тех}: в расчёте нет строк плиты или базы: {р}")
            continue
        до, сп, по = р["до"], р["с"], р["после"]
        факт(all(x == [True, True] for x in до["снять"]), f"{тех}: без плиты лаги, черновой пол, антисептирование отмечены и видны: {до['снять']}")
        факт(до["пено"] == [False, False, True], f"{тех}: без плиты пеноплекса не видно: {до['пено']}")
        факт(all(x == [False, False] for x in сп["снять"]), f"{тех}: с плитой три строки сняты и спрятаны: {сп['снять']}")
        факт(сп["пено"] == [True, True, True], f"{тех}: с плитой пеноплекс отмечен и виден: {сп['пено']}")
        # Базовая строка зависит от толщины: ждём её имя до плиты без слова «пола».
        потолок = [
            н.replace("пола и потолка", "потолка").replace("пола и перекрытий", "перекрытий") for н in до["имена"]]
        факт(all("пола" not in н for н in сп["имена"]) and сп["имена"] == потолок, f"{тех}: с плитой утепление — потолка: {сп['имена']}")
        факт(round(сп["итог"] - до["итог"]) == round(р["цена"]), f"{тех}: итог сдвинулся ровно на цену плиты: {до['итог']} → {сп['итог']}, плита {р['цена']}")
        факт(по["снять"] == до["снять"] and по["пено"] == до["пено"] and по["имена"] == до["имена"] and round(по["итог"]) == round(до["итог"]),
             f"{тех}: снятая плита вернула всё как было")
    факт(not [о for о in ошибки if "supabase.co" not in о], f"ошибок страницы нет: {ошибки[:3]}")
    бр.close()
с.shutdown()

for т in ОТЧЁТ:
    print("    ок ", т)
for т in НАХОДКИ:
    print("  НАХОДКА", т)
if НАХОДКИ:
    sys.exit(1)
print("Чисто: под плитой лаги, черновой пол и антисептирование сняты, пол — пеноплекс, утепление — потолка; без плиты всё как было. Каркас и брус.")
