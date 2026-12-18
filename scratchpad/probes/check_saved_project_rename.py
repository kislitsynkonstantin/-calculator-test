"""Проба: ручной проект в сохранённом расчёте и общий пресет коллеги — себе.

Анатолий, 18.12.2026: «Правит площади давай сделаем невозможным… А вот
название можно менять»; «готовый пресет — это просто созданный новый расчёт»;
новое название — только в этом пресете и только у ручного проекта.
Константин, 18.12.2026: «общий (чужой) пресет можно было сохранить себе в
пресеты личные».

Держит:
  • без сохранённого расчёта площади ручного проекта правятся, как прежде;
  • в открытом своём пресете площади (тёплый контур, открытая и закрытая
    терраса) заперты, название открыто, «Применить» видна;
  • новое имя получает копия проекта в расчёте: проект в «Моих проектах»
    остаётся под прежним именем, в облако копия не пишется, площади те же;
  • имя, занятое другим проектом, не принимается;
  • снимок пресета несёт новое имя и при открытии находит копию;
  • в карточке чужого общего пресета есть «Сохранить себе»; она заводит
    пресет в «Моих» под именем оригинала и выводит из общего режима;
    у своего опубликованного кнопки нет; все кнопки низа карточки — внутри её поля.
"""
import functools, http.server, json, os, pathlib, socketserver, threading, sys
from playwright.sync_api import sync_playwright

КОРЕНЬ = pathlib.Path(os.environ.get("BM_ROOT") or pathlib.Path(__file__).resolve().parent.parent.parent)
ЗДЕСЬ = pathlib.Path(__file__).parent
ЗАГЛУШКА = (ЗДЕСЬ / "stub_sb.js").read_text(encoding="utf-8")
ФИКСТУРА = json.loads((ЗДЕСЬ / "kit_fixture.json").read_text(encoding="utf-8"))
ЦЕНЫ = ("window.__ТАБЛИЦЫ = Object.assign(window.__ТАБЛИЦЫ || {}, " + json.dumps(ФИКСТУРА, ensure_ascii=False) + ");"
        "window.addEventListener('DOMContentLoaded', () => { window._sbProfile = Object.assign(window._sbProfile || {}, { role: 'manager' }); });")
НАХОДКИ, ОТЧЁТ = [], []


def факт(ок, т):
    (ОТЧЁТ if ок else НАХОДКИ).append(т)


class Тихий(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *а):
        pass


ПРОЕКТ = """async () => {
  const ждать = мс => new Promise(r => setTimeout(r, мс));
  const тосты = []; const былТост = window.showToast; window.showToast = т => { тосты.push(String(т)); };
  const вОблако = []; const былоОбл = window.saveCustomProjectToCloud;
  window.saveCustomProjectToCloud = (п) => { вОблако.push(п[0]); };
  const р = {};
  const п = ['Ручная баня 6×4', 2000000, 2100000, 2200000, 1, 'двускатная', 24, 6, 3, null, null, null];
  п._cloudId = 'cp_проба_1'; п._tech = currentTech; п._params = { floorType: '1' };
  customProjects.push(п);
  selectedProject = п; try { updateProjectInfo(); } catch (e) {} calc();
  const поле = ид => document.getElementById(ид);
  const заперты = () => ['epWarm', 'epOpen', 'epClosed'].map(ид => поле(ид).disabled);
  // 1. Расчёт не сохранён.
  setActivePreset(null);
  openEditProject();
  р.безПресета = { заперты: заперты(), имя: поле('epName').disabled };
  closeEditProject();
  // 2. Свой пресет открыт.
  const id = 'preset_проба';
  const все = loadAllPresets(); все[id] = { id, name: 'Расчёт пробы', state: collectState(), savedAt: new Date().toISOString() };
  saveAllPresets(все); setActivePreset(id);
  openEditProject();
  const кн = document.querySelector('#editProjectForm .edit-project-form-actions .btn-confirm-edit');
  р.вПресете = { заперты: заперты(), имя: поле('epName').disabled, применить: !!кн && getComputedStyle(кн).display !== 'none',
    пометка: поле('epNote').textContent };
  // Занятое имя.
  const чужое = (PROJECTS[0] || [])[0];
  поле('epName').value = чужое; confirmEditProject();
  р.занято = { тост: тосты[тосты.length - 1] || '', имя: selectedProject[0], тот: selectedProject === п };
  // Новое имя и попытка подменить площадь.
  поле('epName').value = 'Баня Иванова'; поле('epOpen').value = '40';
  confirmEditProject();
  await ждать(50);
  р.после = { имя: selectedProject[0], копия: selectedProject !== п, оригинал: п[0], терраса: selectedProject[7],
    облако: вОблако.slice(), вСписке: customProjects.includes(selectedProject), цена: selectedProject[2] };
  const снимок = collectState();
  р.снимок = снимок.project && снимок.project.name;
  // Снимок открывается: копии в памяти нет, она приходит из пресета.
  const копия = selectedProject;
  customProjects.splice(customProjects.indexOf(копия), 1);
  try { restoreState(снимок); } catch (e) { р.ошибкаОткрытия = String(e); }
  await ждать(300);
  р.открыт = { имя: selectedProject && selectedProject[0], терраса: selectedProject && selectedProject[7] };
  // Повторная правка копии — без облака.
  вОблако.length = 0;
  openEditProject(); поле('epName').value = 'Баня Иванова, вариант 2'; confirmEditProject();
  р.втораяПравка = { имя: selectedProject[0], облако: вОблако.slice() };
  setActivePreset(null);
  window.saveCustomProjectToCloud = былоОбл; window.showToast = былТост;
  return р; }"""

ОБЩИЙ = """async () => {
  const ждать = мс => new Promise(r => setTimeout(r, мс));
  const я = _sbUser && _sbUser.id;
  const р = {};
  const строка = (код, свой, имя) => ({ short_code: код, id: код, name: имя, author_name: свой ? 'Проба' : 'Анатолий',
    author_id: свой ? я : 'u-другой', is_public: true, visibility: 'public', locked: true, preset_id: свой ? 'preset_свой' : null,
    created_at: '2026-12-01T10:00:00Z', updated_at: '2026-12-01T10:00:00Z', state: {} });
  _sharedPresets.push(строка('500001', false, 'Баня Анатолия · 01.12.26'), строка('500002', true, 'Моя опубликованная'));
  const кнопка = () => document.querySelector('#presetChipCard [data-act="copy-mine"]');
  const открыть = async () => { const з = document.querySelector('#presetChip .pc-body'); з && з.click(); await ждать(250); };
  // Свой опубликованный — кнопки нет.
  _activeSharedCode = '500002'; updateSharedModeIndicator(); await ждать(100); await открыть();
  р.свой = !!кнопка();
  закрытьКарточкуЗначка(); await ждать(100);
  // Чужой.
  _activeSharedCode = '500001'; updateSharedModeIndicator(); await ждать(100); await открыть();
  const к = кнопка();
  р.чужой = { есть: !!к, текст: к ? к.textContent.trim() : '', виден: !!к && к.getBoundingClientRect().width > 0 };
  if (к) {
    const кр = к.getBoundingClientRect(); р.чужой.высота = кр.height;
    const карта = document.getElementById('presetChipCard').getBoundingClientRect();
    // Все кнопки низа — внутри карточки: с третьей кнопкой «Все пресеты» вылезала за край.
    р.чужой.вКарточке = [...к.parentElement.querySelectorAll('button')].every(б => { const г = б.getBoundingClientRect(); const кс = getComputedStyle(document.getElementById('presetChipCard'));
      return г.left >= карта.left + parseFloat(кс.paddingLeft) - 0.5 && г.right <= карта.right - parseFloat(кс.paddingRight) + 0.5; })
      && к.parentElement.scrollWidth <= к.parentElement.clientWidth;
  }
  const было = Object.keys(loadAllPresets()).length;
  if (к) к.click();
  await ждать(200);
  const д = document.querySelector('#presetNameDialog input');
  р.диалог = д ? д.value : null;
  const ок = [...document.querySelectorAll('#presetNameDialog button')].find(б => б.textContent === 'Сохранить');
  if (ок) ок.click();
  await ждать(600);
  const все = loadAllPresets();
  const нов = activePresetId && все[activePresetId];
  р.итог = { общий: _activeSharedCode, новых: Object.keys(все).length - было, имя: нов ? нов.name : null,
    открыт: !!activePresetId };
  return р; }"""

socketserver.TCPServer.allow_reuse_address = True
с = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Тихий, directory=str(КОРЕНЬ)))
threading.Thread(target=с.serve_forever, daemon=True).start()
хром = os.environ.get("BM_CHROMIUM") or str(sorted(pathlib.Path("/opt/pw-browsers").glob("chromium-*/chrome-linux*/chrome"))[-1])

with sync_playwright() as pw:
    бр = pw.chromium.launch(executable_path=хром, args=["--no-sandbox"])
    for ш in (1440, 390):
        стр = бр.new_page(viewport={"width": ш, "height": 900})
        ошибки = []
        стр.on("pageerror", lambda e: ошибки.append(str(e)))
        стр.route("**/fonts.googleapis.com/**", lambda r: r.abort())
        стр.add_init_script(ЗАГЛУШКА)
        стр.add_init_script(ЦЕНЫ)
        стр.goto(f"http://127.0.0.1:{с.server_address[1]}/index.html", wait_until="load")
        стр.wait_for_timeout(2500)
        стр.evaluate("() => { const б = document.getElementById('pricingErrorScreen'); if (б) б.style.display = 'none'; selectProjectOption(0); calc(); }")
        стр.wait_for_timeout(400)
        н = f"[{ш}]"
        if ш == 1440:
            р = стр.evaluate(ПРОЕКТ)
            print("   ", json.dumps(р, ensure_ascii=False)[:900])
            факт(р["безПресета"]["заперты"] == [False, False, False] and not р["безПресета"]["имя"], f"{н} без пресета площади и имя правятся")
            факт(р["вПресете"]["заперты"] == [True, True, True], f"{н} в пресете площади заперты: {р['вПресете']['заперты']}")
            факт(not р["вПресете"]["имя"] and р["вПресете"]["применить"], f"{н} в пресете имя открыто и «Применить» видна")
            факт("площади не меняются" in р["вПресете"]["пометка"], f"{н} пометка в окне: {р['вПресете']['пометка']!r}")
            факт("уже есть" in р["занято"]["тост"] and р["занято"]["тот"] and р["занято"]["имя"] == "Ручная баня 6×4", f"{н} занятое имя не принято: {р['занято']}")
            п = р["после"]
            факт(п["имя"] == "Баня Иванова" and п["копия"] and п["вСписке"], f"{н} новое имя у копии в расчёте")
            факт(п["оригинал"] == "Ручная баня 6×4", f"{н} проект в «Моих проектах» под прежним именем: {п['оригинал']!r}")
            факт(п["облако"] == [], f"{н} копия в облако не ушла: {п['облако']}")
            факт(п["терраса"] == 6, f"{н} площадь террасы прежняя: {п['терраса']}")
            факт(р["снимок"] == "Баня Иванова", f"{н} снимок пресета несёт новое имя: {р['снимок']!r}")
            факт(р.get("открыт", {}).get("имя") == "Баня Иванова" and not р.get("ошибкаОткрытия"), f"{н} снимок открывается с копией: {р.get('открыт')} {р.get('ошибкаОткрытия', '')}")
            факт(р["втораяПравка"]["имя"] == "Баня Иванова, вариант 2" and р["втораяПравка"]["облако"] == [], f"{н} повторная правка копии — без облака: {р['втораяПравка']}")
        р2 = стр.evaluate(ОБЩИЙ)
        print("   ", json.dumps(р2, ensure_ascii=False)[:600])
        факт(not р2["свой"], f"{н} у своего опубликованного «Сохранить себе» нет")
        ч = р2["чужой"]
        факт(ч["есть"] and ч["виден"] and ч["текст"] == "Сохранить себе", f"{н} у чужого общего есть «Сохранить себе»: {ч}")
        факт(ч.get("вКарточке", False), f"{н} кнопки низа не вылезают из карточки")
        факт(ч.get("высота", 0) >= 32, f"{н} высота кнопки {ч.get('высота')} px")
        факт(р2["диалог"] == "Баня Анатолия · 01.12.26", f"{н} имя в диалоге — как у оригинала: {р2['диалог']!r}")
        и = р2["итог"]
        факт(и["общий"] is None and и["новых"] == 1 and и["открыт"] and и["имя"] == "Баня Анатолия · 01.12.26", f"{н} копия в «Моих», общий режим снят: {и}")
        стр.screenshot(path=str(ЗДЕСЬ / f"кадр_себе_{ш}.png")) if os.environ.get("BM_SHOT") else None
        for о in [о for о in ошибки if "supabase.co" not in о][:3]:
            факт(False, f"{н} ошибка страницы: {о[:160]}")
        стр.close()
    бр.close()
с.shutdown()

for т in ОТЧЁТ:
    print("    ок ", т)
for т in НАХОДКИ:
    print("  НАХОДКА", т)
if НАХОДКИ:
    sys.exit(1)
print("Чисто: в сохранённом расчёте у ручного проекта правится только название, и только в этом расчёте; чужой общий пресет сохраняется себе.")
