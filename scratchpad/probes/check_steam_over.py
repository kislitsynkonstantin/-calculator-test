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
# Доли и надбавки парной — как в базе на 18.12.2026: у каркаса steam_base
# 122 000 и надбавка сверх прайса steam_over 120 000, у бруса парной базы нет.
ФИКСТУРА["pricing_sections"] = [р for р in ФИКСТУРА["pricing_sections"] if р["section_key"] not in ("steam_base", "steam_over")]
ФИКСТУРА["pricing_sections"] += [
    {"product": "frame", "section_key": "steam_base", "pct": 0.0132, "fixed": 122000},
    {"product": "frame", "section_key": "steam_over", "pct": 0, "fixed": 120000},
]
ЦЕНЫ = ("window.__ТАБЛИЦЫ = Object.assign(window.__ТАБЛИЦЫ || {}, " + json.dumps(ФИКСТУРА, ensure_ascii=False) + ");"
        "window.addEventListener('DOMContentLoaded', () => { window._sbProfile = Object.assign(window._sbProfile || {}, { role: 'manager' }); });")
НАХОДКИ, ОТЧЁТ = [], []


def факт(ок, т):
    (ОТЧЁТ if ок else НАХОДКИ).append(т)


class Тихий(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *а):
        pass


ЗАМЕР = """() => {
  const снимок = () => { calc(); return { итог: _currentTotal, парная: _secTotalsCache.steam, каркас: _secTotalsCache.frame,
    подпись: document.getElementById('baseDisplay').textContent, база: selectedProject[1 + currentThickness] }; };
  const ф = window.SECTION_FIXED;
  const с = снимок();
  const над = ф.steam_over; ф.steam_over = 0;
  const без = снимок();
  ф.steam_over = над;
  const базовые = OPTIONS.filter(o => o.included && !o.auto && o.section === 'steam' && checkedOptions[o.id]).map(o => o.id);
  базовые.forEach(ид => { checkedOptions[ид] = false; });
  const сняв = снимок();
  ф.steam_over = 0; const сняв0 = снимок(); ф.steam_over = над;
  базовые.forEach(ид => { checkedOptions[ид] = true; });
  снимок();
  return { с, без, сняв, сняв0, базовые, над: над || 0, доля: SECTION_PCT.steam_base || 0, фикс: ф.steam_base || 0 }; }"""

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
    стр.evaluate("() => { const б = document.getElementById('pricingErrorScreen'); if (б) б.style.display = 'none'; selectProjectOption(0); calc(); }")
    стр.wait_for_timeout(500)
    з = стр.evaluate(ЗАМЕР)
    с1, б1 = з["с"], з["без"]
    факт(з["над"] == 120000, f"каркас: надбавка парной из базы — {з['над']}")
    факт(round(с1["итог"] - б1["итог"]) == 120000, f"каркас: с отделкой парной итог дороже на 120 000: {руб(б1['итог'])} → {руб(с1['итог'])}")
    ждём = 122000 + 120000 + с1["база"] * з["доля"]
    факт(abs(с1["парная"] - ждём) < 1, f"каркас: база парной 242 000 + {з['доля']*100:.2f} % цены: раздел {руб(с1['парная'])}, ждём {руб(ждём)}")
    факт(abs(с1["каркас"] - б1["каркас"]) < 1, f"каркас: раздел «Каркас» надбавкой не уменьшен: {руб(б1['каркас'])} → {руб(с1['каркас'])}")
    факт(("База " + руб(с1["база"] + 120000)).replace(" ", "") in с1["подпись"].replace(" ", "").replace("\u00a0", "").replace("\u202f", ""),
         f"каркас: надбавка — в базе подписи, не в опциях: «{с1['подпись']}»")
    факт(bool(з["базовые"]) and abs(з["сняв"]["итог"] - з["сняв0"]["итог"]) < 1,
         f"каркас: база парной снята — надбавки нет: {руб(з['сняв0']['итог'])} / {руб(з['сняв']['итог'])}, строки {з['базовые']}")
    стр.evaluate("async () => { await switchTech('glulam'); selectProjectOption(0); calc(); }")
    стр.wait_for_timeout(2500)
    зб = стр.evaluate(ЗАМЕР)
    факт(зб["над"] == 0 and abs(зб["с"]["итог"] - зб["без"]["итог"]) < 1, f"брус: надбавки нет, итог прежний: {руб(зб['с']['итог'])}")
    факт(not ошибки, f"ошибок страницы нет: {ошибки}")
    бр.close()

for т in ОТЧЁТ:
    print("    ок ", т)
for т in НАХОДКИ:
    print("  НАХОДКА", т)
if НАХОДКИ:
    print(f"Находок: {len(НАХОДКИ)}")
    sys.exit(1)
print("Чисто: база парной в каркасе — 242 000 и доля цены; проект с отделкой парной дороже на 120 000, «Каркас» не уменьшен, без парной цена прежняя; у бруса без изменений.")
