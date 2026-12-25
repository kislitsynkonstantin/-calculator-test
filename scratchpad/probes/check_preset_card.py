#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Карточка пресета во вкладках: «Пресет / Журнал / Проверка».

Константин 28.09.2026: «Внедряй новые варианты макетов. Добавь сразу действия
в пресете все с полоской. Проработай чек-лист: внеси на проверку только те
пункты, в которых ты уверен». Итоговый макет — mockups/preset-card-final.html.

Проба держит:
  • свой пресет из «Моих» — значок «Мой пресет» с облаком; без связи — экран
    тёплым цветом и тёплая строка в карточке; опубликованный — глобус, а
    замок только в раскрытом мини-окне; в «Общих» замок и на значке;
  • карточка: пять вкладок (с 17.10.2026 — и «Чат»), в строке «Опубликовать», звезда и «Все пресеты» —
    одной строкой, с зазором от поля карточки, поле нажатия 44 px;
  • «Мои / Общие»: переход в обе стороны; открытие замка из «Моих» переводит
    пресет в «Общие», и «Мои» при открытом замке недоступны;
  • «⋯» → «Снять с публикации» → подтверждение в карточке (с пояснением о сохранении ссылки,
    фокус на «Отмене», Escape снимает по слою) → снятие; открытый в «Общих»
    пресет после снятия открывается в «Моих»;
  • «Журнал»: все действия этого пресета — и только его — листаются внутри;
    под набором опций — сами опции, птичка раскрывает все подробности и
    переживает перерисовку; открытие пресета подписано «как мой» / «как
    общий» — и здесь, и в полном журнале,
    «Открыть в журнале действий» ведёт в журнал с фильтром по пресету за всё
    время;
  • «Проверка»: замечание о водостоке при фасаде без водостока (стоп), о
    Rockwool в своей опции; нажатие ведёт к разделу и подсвечивает его;
    отмеченный водосток замечание снимает; счётчик на вкладке равен числу
    замечаний;
  • чужой общий — серым, без меню «⋯»; чужой неопубликованный, открытый по
    коду, — облако, «Пресет · автор», замок закрыт, «Пресет по коду» в окне;
  • вёрстка на 320, 390, 768 и 1440, днём и ночью: карточка в кадре, ничего не
    выходит за поле карточки и не обрезано, страница не едет вбок.

    python3 check_preset_card.py
"""
import os, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import check_preset_chip as м
from playwright.sync_api import sync_playwright

СНИМКИ = pathlib.Path(os.environ.get("BM_SHOTS") or "/tmp")
НАХОДКИ = []


def плохо(т):
    НАХОДКИ.append(т)


# Вёрстка карточки: кадр, поле карточки, обрезка, поля нажатия, одна строка.
ВЁРСТКА = """() => {
  const к = document.getElementById('presetChipCard');
  const r = к.getBoundingClientRect(), cs = getComputedStyle(к);
  const внутр = { l: r.left + parseFloat(cs.borderLeftWidth) + parseFloat(cs.paddingLeft),
                  r: r.right - parseFloat(cs.borderRightWidth) - parseFloat(cs.paddingRight),
                  b: r.bottom - parseFloat(cs.borderBottomWidth) - parseFloat(cs.paddingBottom) };
  const н = [];
  if (r.left < 4 || r.right > innerWidth - 4 || r.top < 4 || r.bottom > innerHeight) н.push('карточка вне кадра ' + JSON.stringify([r.left, r.top, r.right, r.bottom].map(Math.round)));
  if (document.documentElement.scrollWidth > innerWidth + 1) н.push('страница шире экрана: ' + document.documentElement.scrollWidth);
  const видна = э => { const б = э.getBoundingClientRect(); return б.width > 0 && б.height > 0 && getComputedStyle(э).visibility !== 'hidden'; };
  const пане = к.querySelector('.pc-pane.on');
  const пр = пане ? пане.getBoundingClientRect() : null;
  к.querySelectorAll('button, .pc-st, .pc-meta, .pc-q, .pc-conf').forEach(э => {
    if (!видна(э)) return;
    if (пр && пане.contains(э)) { const б = э.getBoundingClientRect(); if (б.bottom < пр.top || б.top > пр.bottom) return; }  // уехало в прокрутку панели
    const б = э.getBoundingClientRect(), имя = (э.getAttribute('data-act') || э.className || э.tagName) + ' «' + (э.innerText || '').trim().slice(0, 18) + '»';
    const абс = getComputedStyle(э).position === 'absolute';
    if (абс) { if (б.left < r.left || б.right > r.right || б.top < r.top) н.push(имя + ' выходит за карточку'); return; }
    if (э.closest('.pc-menu')) return;
    if (б.left < внутр.l - 0.5 || б.right > внутр.r + 0.5) н.push(имя + ' заходит в поле карточки: ' + Math.round(б.left - внутр.l) + '/' + Math.round(внутр.r - б.right));
    // Обрезка — по самому тексту, а не по scrollWidth: невидимое поле нажатия
    // (::before с отрицательными отступами) scrollWidth тоже считает.
    if (э.tagName === 'BUTTON') {
      const д = document.createRange(); д.selectNodeContents(э);
      const т = [...д.getClientRects()].filter(x => x.width > 0);
      const bs = getComputedStyle(э);
      const лв = б.left + parseFloat(bs.borderLeftWidth), пр_ = б.right - parseFloat(bs.borderRightWidth);
      if (т.some(x => x.left < лв - 0.5 || x.right > пр_ + 0.5)) н.push(имя + ' обрезана по тексту');
      if (bs.whiteSpace !== 'nowrap' && т.length && new Set(т.map(x => Math.round(x.top))).size > 2 && э.closest('.pc-row')) н.push(имя + ' переносится');
    }
  });
  // Строки кнопок: одна строка, зазор между кнопками, поле нажатия 44.
  к.querySelectorAll('.pc-row').forEach(ряд => {
    if (!видна(ряд)) return;
    if (пр && пане.contains(ряд)) { const б = ряд.getBoundingClientRect(); if (б.top > пр.bottom) return; }
    const кн = [...ряд.querySelectorAll(':scope > button')].filter(видна);
    const верх = кн.map(б => Math.round(б.getBoundingClientRect().top));
    if (new Set(верх).size > 1) н.push('кнопки строки не в одну строку: ' + кн.map(б => (б.innerText || б.getAttribute('data-act')).trim()).join(' | '));
    кн.forEach((б, i) => {
      const bb = б.getBoundingClientRect(), с = getComputedStyle(б, '::before');
      const h = bb.height - (parseFloat(с.top) || 0) - (parseFloat(с.bottom) || 0);
      if (h < 43.5) н.push('поле нажатия «' + б.innerText.trim() + '» ' + Math.round(h) + ' px');
      if (i && bb.left - кн[i - 1].getBoundingClientRect().right < 4) н.push('кнопки впритык: «' + кн[i - 1].innerText.trim() + '» и «' + б.innerText.trim() + '»');
    });
  });
  к.querySelectorAll('.pc-tab, .pc-seg button, .pc-x, .pc-more').forEach(э => {
    if (!видна(э)) return;
    const bb = э.getBoundingClientRect(), с = getComputedStyle(э, '::before');
    const h = bb.height - (parseFloat(с.top) || 0) - (parseFloat(с.bottom) || 0);
    if (h < 36) н.push('поле нажатия ' + (э.getAttribute('data-act') || э.className) + ' ' + Math.round(h) + ' px');
  });
  // Низ панели: кнопка полного журнала не уходит под край карточки.
  const низ = к.querySelector('.pc-pane.on .pc-lg-foot button');
  if (низ && видна(низ) && низ.getBoundingClientRect().bottom > внутр.b + 8.5) н.push('«Открыть в журнале действий» под краем карточки');
  return н;
}"""

ВИД = """() => { const з = document.getElementById('presetChip'), к = document.getElementById('presetChipCard');
  return { класс: з.className, надпись: ((з.querySelector('.pc-lbl') || {}).textContent || ''), замок: !!з.querySelector('.pc-lk'),
    svg: (з.querySelector('.pc-body svg') || {}).innerHTML || '', цветЗначка: з.querySelector('.pc-body svg') ? getComputedStyle(з.querySelector('.pc-body svg')).color : '',
    рамка: getComputedStyle(з).borderTopColor,
    открыта: к.classList.contains('show'), текст: к.innerText.replace(/\\s+/g, ' '), надзаг: ((к.querySelector('.pc-k') || {}).textContent || ''),
    вкладки: к.querySelectorAll('.pc-tab').length, ещё: !!к.querySelector('.pc-more'),
    мои: к.querySelector('[data-act="to-mine"]') ? { нажата: к.querySelector('[data-act="to-mine"]').getAttribute('aria-pressed'), выкл: к.querySelector('[data-act="to-mine"]').disabled } : null,
    общие: к.querySelector('[data-act="to-shared"]') ? к.querySelector('[data-act="to-shared"]').getAttribute('aria-pressed') : null,
    активный: activePresetId, общий: _activeSharedCode }; }"""


def открыть(стр):
    if not стр.evaluate("() => document.getElementById('presetChipCard').classList.contains('show')"):
        стр.locator("#presetChip .pc-body").click()
    стр.wait_for_timeout(350)


def вкладка(стр, в):
    стр.locator(f"#pcTab-{в}").click(); стр.wait_for_timeout(400)


def вёрстка(стр, н, что):
    for т in стр.evaluate(ВЁРСТКА):
        плохо(f"{н} {что}: {т}")


def начать(бр, порт, ш, в, ночь):
    стр = бр.new_page(viewport={"width": ш, "height": в})
    ошибки = []
    стр.on("pageerror", lambda e: ошибки.append(str(e)))
    стр.add_init_script(м.ЗАГЛУШКА + "\n" + м.ТАБЛИЦЫ_JS + "\nObject.assign(window.__ТАБЛИЦЫ.profiles[0],{role:'admin',is_active:true});")
    стр.goto(f"http://127.0.0.1:{порт}/index.html", wait_until="load"); стр.wait_for_timeout(2500)
    стр.evaluate("""async (ночь) => { const б = document.getElementById('pricingErrorScreen'); if (б) б.style.display = 'none';
      applyUiStyle('blank', false); document.body.classList.toggle('dark', ночь);
      window.__тосты = []; const был = window.showToast; window.showToast = function (т) { window.__тосты.push(String(т)); return был.apply(this, arguments); };
      window.__RPC.set_preset_lock = () => new Promise(r => setTimeout(() => r(true), 300));
      window.__RPC.admin_unpublish_preset = () => new Promise(r => setTimeout(() => r(true), 300));
      selectProjectOption(0); await new Promise(r => setTimeout(r, 900)); }""", ночь)
    стр.locator("#presetChip .pc-body").click(); стр.wait_for_timeout(300)
    стр.locator("#presetChipCard .pc-save").click(); стр.wait_for_timeout(300)
    if стр.locator("#pcName").count():
        стр.locator("#pcName").press("Enter")
    elif стр.locator("#presetNameDialog input").count():
        стр.locator("#presetNameDialog input").press("Enter")
    стр.wait_for_timeout(2600)
    return стр, ошибки


def снимок(стр, имя):
    стр.screenshot(path=str(СНИМКИ / f"card-{имя}.png"))


def полный(бр, порт, ш, в, ночь):
    н = f"[{ш}{' ночь' if ночь else ''}]"
    стр, ошибки = начать(бр, порт, ш, в, ночь)
    с = стр.evaluate(ВИД)
    код = стр.evaluate("() => { const p = loadAllPresets()[activePresetId]; return p && (p.shortCode || p.sharedId); }")
    ид = с["активный"]
    if с["надпись"] != "Мой пресет" or "pc-own" not in с["класс"] or с["замок"] or "M9.3 13.6" not in с["svg"]:
        плохо(f"{н} сохранённый пресет: значок не «Мой пресет» с облаком без замка: {с['класс']} «{с['надпись']}»")
    if not код:
        плохо(f"{н} пресету не выдан код — дальше проверять нечего"); стр.close(); return
    открыть(стр)
    с = стр.evaluate(ВИД)
    # С 2.5.19 (4) вкладок четыре: «Сводка» — внутри «Пресета»; строка о сохранении —
    # «Сохранён <дата> · в «Общих» …» со значком облака вместо слов.
    if с["вкладки"] != 4 or с["надзаг"].lower() != "мой пресет" or "Сохранён" not in с["текст"] or "Опубликовать" not in с["текст"] or с["ещё"]:
        плохо(f"{н} карточка своего пресета: {с['текст'][:160]}")
    вёрстка(стр, н, "свой, «Пресет»")
    снимок(стр, f"own-{ш}{'-n' if ночь else ''}")
    # ── без связи: экран тёплым и тёплая строка ──
    стр.evaluate("() => { _вОчередь(loadAllPresets()[activePresetId]); }"); стр.wait_for_timeout(300)
    с = стр.evaluate(ВИД)
    тёплый = "rgb(224, 176, 112)" if ночь else "rgb(192, 96, 16)"
    if "pc-loc" not in с["класс"] or 'x="3" y="4"' not in с["svg"] or с["цветЗначка"] != тёплый or "Нет связи" not in с["текст"]:
        плохо(f"{н} без связи: значок {с['класс']} цвет {с['цветЗначка']}, карточка «{с['текст'][:120]}»")
    вёрстка(стр, н, "без связи")
    стр.evaluate("() => { _записатьОчередь({}); }"); стр.wait_for_timeout(300)
    if "pc-loc" in стр.evaluate(ВИД)["класс"]:
        плохо(f"{н} связь вернулась, а значок остался экраном")
    # ── журнал: только этот пресет, листается, ведёт в полный журнал ──
    стр.evaluate("""(код) => { const т = window.__ТАБЛИЦЫ; т.events = (т.events || []).filter(e => e.created_at);
      const д = Date.now();
      for (let i = 0; i < 30; i++) т.events.push({ id: 'e' + i, user_id: 'u-проба', event_type: i % 3 ? 'options_batch' : 'discount_changed',
        created_at: new Date(д - i * 3.7 * 3600 * 1000).toISOString(), project_name: 'Проба дом 8×8',
        details: { presetCode: код, preset: 'Проба', rows: i % 3 ? [{ k: 'Добавлены', b: 'Метка-этого ' + i + '\\nВторая опция' }] : [{ k: 'Скидка', a: '0 %', b: (i % 7) + ' %' }] } });
      for (let i = 0; i < 5; i++) т.events.push({ id: 'x' + i, user_id: 'u-проба', event_type: 'options_batch', created_at: new Date(д - i * 3600 * 1000).toISOString(),
        details: { presetCode: '999999', rows: [{ k: 'Добавлены', b: 'Чужая-метка ' + i }] } });
      _журналПресета = { код: '', события: null, ошибка: '', грузится: false, когда: 0 }; }""", код)
    вкладка(стр, "l"); стр.wait_for_timeout(500)
    ж = стр.evaluate("""() => { const к = document.getElementById('presetChipCard'), л = к.querySelector('.pc-lg-sc');
      const строк = к.querySelectorAll('.pc-lg li:not(.pc-lg-day):not(.pc-lg-more)').length, т = к.innerText;
      const было = л ? л.scrollTop : 0; if (л) л.scrollTop = 200;
      return { строк, чужие: т.includes('Чужая-метка'), свои: т.includes('Метка-этого'), дни: к.querySelectorAll('.pc-lg-day').length,
               листается: !!л && л.scrollHeight > л.clientHeight + 20, сдвиг: л ? л.scrollTop - было : 0 }; }""")
    if ж["строк"] < 30 or ж["чужие"] or not ж["свои"] or ж["дни"] < 2 or not ж["листается"] or ж["сдвиг"] < 100:
        плохо(f"{н} журнал пресета: {ж}")
    # Подробности раскрываются птичкой, как в полном журнале (Константин,
    # 29.09.2026): под «Набор опций изменён» — сами опции, а не только итог.
    стр.evaluate("() => { const л = document.querySelector('#presetChipCard .pc-lg-sc'); if (л) л.scrollTop = 0; }")
    рз = стр.evaluate("""() => { const к = document.getElementById('presetChipCard');
      const стр_ = [...к.querySelectorAll('.pc-lg li.pc-lg-has')];
      const первая = стр_[0]; if (!первая) return { нет: true };
      const свод = (первая.querySelector('.pc-lg-d') || {}).textContent || '';
      const кн = первая.querySelector('.pc-lg-chev'), b = кн.getBoundingClientRect(), с = getComputedStyle(кн, '::before');
      const поле = [b.width - (parseFloat(с.left) || 0) - (parseFloat(с.right) || 0), b.height - (parseFloat(с.top) || 0) - (parseFloat(с.bottom) || 0)];
      return { строк: стр_.length, свод, поле: поле.map(Math.round), итогВСводе: /^Итог/.test(свод) }; }""")
    if рз.get("нет") or рз["итогВСводе"] or "Метка-этого" not in рз["свод"] or min(рз["поле"]) < 43.5:
        плохо(f"{н} журнал: у строки с опциями нет птички, под действием итог вместо опций или поле птички мало: {рз}")
    if not рз.get("нет"):
        стр.locator("#presetChipCard .pc-lg-chev").first.click(); стр.wait_for_timeout(300)
        от = стр.evaluate("""() => { const л = document.querySelector('#presetChipCard .pc-lg li.open'); if (!л) return null;
          return { пункты: [...л.querySelectorAll('.pc-lg-xl li')].map(x => x.textContent), ключи: [...л.querySelectorAll('.pc-lg-xk')].map(x => x.textContent),
                   нажата: л.querySelector('.pc-lg-chev').getAttribute('aria-expanded'), свод: !!л.querySelector('.pc-lg-d'),
                   фокус: document.activeElement && document.activeElement.classList.contains('pc-lg-chev'),
                   карточка: document.getElementById('presetChipCard').classList.contains('show') }; }""")
        if not от or len(от["пункты"]) < 2 or "Вторая опция" not in от["пункты"] or "Добавлены" not in от["ключи"] or от["нажата"] != "true" or от["свод"] or not от["фокус"] or not от["карточка"]:
            плохо(f"{н} журнал: раскрытая строка не показала список опций: {от}")
        вёрстка(стр, н, "«Журнал», строка раскрыта")
        снимок(стр, f"log-open-{ш}{'-n' if ночь else ''}")
        стр.evaluate("() => { _журналПресета.когда = 0; заполнитьКарточкуЗначка(); }"); стр.wait_for_timeout(200)
        if not стр.evaluate("() => !!document.querySelector('#presetChipCard .pc-lg li.open .pc-lg-xl')"):
            плохо(f"{н} журнал: раскрытая строка свернулась от перерисовки карточки")
        стр.locator("#presetChipCard .pc-lg li.open .pc-lg-chev").click(); стр.wait_for_timeout(250)
        if стр.evaluate("() => !!document.querySelector('#presetChipCard .pc-lg li.open')"):
            плохо(f"{н} журнал: второе нажатие птички не свернуло строку")
    # Подвал плашкой (вариант 06, Константин 29.09.2026): слева число действий,
    # справа ссылка, плашка нажимается целиком и не выше строки ленты по весу.
    пл = стр.evaluate("""() => { const б = document.querySelector('#presetChipCard .pc-lg-plate'); if (!б) return null;
      const r = б.getBoundingClientRect(), к = document.getElementById('presetChipCard').getBoundingClientRect();
      const н = б.querySelector('.pc-lg-pn'), л = б.querySelector('.pc-lg-pl');
      return { число: н ? н.textContent : '', ссылка: л ? л.textContent : '', в: Math.round(r.height), ш: Math.round(r.width),
               слева: н && л ? н.getBoundingClientRect().right < л.getBoundingClientRect().left : false,
               рамка: getComputedStyle(б).borderTopWidth, фон: getComputedStyle(б).backgroundColor }; }""")
    if not пл or not re.match(r"^\d+\+? действ", пл["число"]) or "В журнал действий" not in пл["ссылка"] or пл["в"] < 44 or not пл["слева"] or пл["рамка"] != "0px" or пл["фон"] in ("rgba(0, 0, 0, 0)", "transparent"):
        плохо(f"{н} подвал журнала не плашкой с числом слева и ссылкой справа: {пл}")
    вёрстка(стр, н, "«Журнал»")
    снимок(стр, f"log-{ш}{'-n' if ночь else ''}")
    стр.locator("#presetChipCard [data-act='to-log']").click(); стр.wait_for_timeout(900)
    пж = стр.evaluate("() => ({ открыт: getComputedStyle(document.getElementById('actionLogOverlay')).display !== 'none', пресет: _alПресет, период: _alПериод, карточка: document.getElementById('presetChipCard').classList.contains('show'), подпись: (document.getElementById('alSub') || {}).textContent || '' })")
    if not пж["открыт"] or пж["пресет"] != код or пж["период"] != "всё" or пж["карточка"]:
        плохо(f"{н} «Открыть в журнале действий»: {пж}")
    стр.evaluate("() => { closeActionLog(); _alПресет = null; _alПериод = '7'; }"); стр.wait_for_timeout(300)
    # ── проверка ──
    открыть(стр); вкладка(стр, "c")
    пр = стр.evaluate("""() => { const к = document.getElementById('presetChipCard');
      return { текст: к.innerText.replace(/\\s+/g, ' '), замечаний: к.querySelectorAll('.pc-ck li').length + к.querySelectorAll('.pc-q').length,
               счёт: +(((к.querySelector('#pcTab-c .pc-cnt') || {}).textContent) || 0), стоп: к.querySelectorAll('.pc-ck .pc-stop').length }; }""")
    if "водосточную" not in пр["текст"] or пр["стоп"] < 1 or пр["счёт"] != пр["замечаний"]:
        плохо(f"{н} проверка: нет стопа о водостоке или счётчик не равен числу замечаний и подсказок: {пр}")
    вёрстка(стр, н, "«Проверка»")
    снимок(стр, f"check-{ш}{'-n' if ночь else ''}")
    # С 29.09.2026 замечание ведёт к самой строке опции водостока, а не к шапке
    # раздела (подробно держит check_preset_check_jump.py); здесь — что переход
    # пришёл в раздел «Кровля»: к строке в нём или, если строки нет, к шапке.
    строка_ид = стр.locator("#presetChipCard .pc-ck button").first.get_attribute("data-el") or ""
    стр.locator("#presetChipCard .pc-ck button").first.click(); стр.wait_for_timeout(1100)
    пер = стр.evaluate("""(ид) => { const ш = document.querySelector('#sec_opts_roof').closest('.card').querySelector('.section-header');
      const с = ид && document.getElementById(ид), б = (с || ш).getBoundingClientRect();
      return { строка: !!с && с.closest('#sec_opts_roof') !== null, вспышка: с ? с.classList.contains('pc-flash-row') : ш.classList.contains('pc-flash'),
               верх: Math.round(б.top), низ: Math.round(б.bottom), карточка: document.getElementById('presetChipCard').classList.contains('show') }; }""", строка_ид)
    if not пер["вспышка"] or пер["карточка"] or пер["верх"] < 0 or пер["низ"] > стр.viewport_size["height"] or (строка_ид and not пер["строка"]):
        плохо(f"{н} переход в раздел «Кровля» из замечания: {пер}")
    стр.evaluate("""() => { toggleOpt('r6'); customOptions.insulation = customOptions.insulation || [];
      customOptions.insulation.push({ id: 99991, name: 'Утеплитель Rockwool Лайт Баттс 50 мм', price: 0, checked: true }); }""")
    стр.wait_for_timeout(400)
    открыть(стр); вкладка(стр, "c")
    т = стр.evaluate("() => document.getElementById('presetChipCard').innerText")
    if "водосточную" in т or "Rockwool" not in т:
        плохо(f"{н} после водостока и Rockwool замечания не те: {т[:200]!r}")
    стр.evaluate("() => { customOptions.insulation.pop(); }")
    вкладка(стр, "p")
    # ── публикация ──
    стр.locator("#presetChipCard [data-act='publish']").click(); стр.wait_for_timeout(1500)
    с = стр.evaluate(ВИД)
    # В «Моих» замка на значке нет и у опубликованного (Константин, 29.09.2026:
    # «чтобы не путать менеджеров»); в раскрытом мини-окне он есть.
    # Опубликованный — тот же «Мой пресет», отличает его глобус (Константин,
    # 29.09.2026: «„опубликован“ убери — по глобусу и так понятно»).
    if с["надпись"] != "Мой пресет" or 'r="9.2"' not in с["svg"] or с["замок"] or "Снять замок" not in с["текст"] or not с["ещё"] or not с["мои"] or с["мои"]["нажата"] != "true" or с["мои"]["выкл"]:
        плохо(f"{н} после публикации: «{с['надпись']}» замок {с['замок']} ⋯ {с['ещё']} «Мои» {с['мои']}")
    вёрстка(стр, н, "опубликован, «Мои»")
    снимок(стр, f"pub-{ш}{'-n' if ночь else ''}")
    # «Общие» и обратно
    стр.locator("#presetChipCard [data-act='to-shared']").click(); стр.wait_for_timeout(700); открыть(стр)
    с = стр.evaluate(ВИД)
    if с["общий"] != код or с["активный"] or с["надзаг"].lower() != "общий пресет · мой" or с["общие"] != "true" or not с["замок"]:
        плохо(f"{н} «Общие»: общий {с['общий']}, свой {с['активный']}, «{с['надзаг']}», нажата {с['общие']}, замок на значке {с['замок']}")
    стр.locator("#presetChipCard [data-act='to-mine']").click(); стр.wait_for_timeout(700); открыть(стр)
    с = стр.evaluate(ВИД)
    if с["активный"] != ид or с["общий"]:
        плохо(f"{н} «Мои» из «Общих» не открыли свой пресет: {с['активный']} / {с['общий']}")
    # Открытие пишется в журнал с меткой, где открыт, и обе ленты — мини-окно
    # и полный журнал — говорят «как мой» / «как общий» (Константин, 29.09.2026).
    откр = стр.evaluate("""(код) => { const т = window.__ТАБЛИЦЫ; const сейчас = Date.now();
      (т.events || []).forEach((e, i) => { if (!e.created_at) e.created_at = new Date(сейчас - 1000 * (60 - i)).toISOString(); });
      return (т.events || []).filter(e => e.event_type === 'preset_opened' && (e.details || {}).presetCode === код).map(e => (e.details || {}).opened || ''); }""", код)
    if "shared" not in откр or "mine" not in откр:
        плохо(f"{н} открытие в «Общих» и в «Моих» не записано с меткой: {откр}")
    стр.evaluate("() => { _журналПресета = { код: '', события: null, ошибка: '', грузится: false, когда: 0 }; }")
    вкладка(стр, "l"); стр.wait_for_timeout(500)
    тж = стр.evaluate("() => document.querySelector('#presetChipCard .pc-lg-sc').innerText")
    if "Пресет открыт как общий" not in тж or "Пресет открыт как мой" not in тж:
        плохо(f"{н} журнал мини-окна не говорит, как открыт пресет: {тж[:200]!r}")
    стр.locator("#presetChipCard [data-act='to-log']").click(); стр.wait_for_timeout(900)
    тп = стр.evaluate("() => (document.getElementById('alFeed') || {}).innerText || ''")
    if "Пресет открыт как общий" not in тп or "Пресет открыт как мой" not in тп:
        плохо(f"{н} полный журнал не говорит, как открыт пресет: {тп[:200]!r}")
    стр.evaluate("() => { closeActionLog(); _alПресет = null; _alПериод = '7'; }"); стр.wait_for_timeout(300)
    открыть(стр); вкладка(стр, "p")
    # открытие замка из «Моих» переводит в «Общие», «Мои» недоступны
    стр.locator("#presetChipCard [data-act='lock']").click(); стр.wait_for_timeout(1200); открыть(стр)
    с = стр.evaluate(ВИД)
    if с["общий"] != код or not с["мои"] or not с["мои"]["выкл"] or "Закрыть замок" not in с["текст"]:
        плохо(f"{н} открытие замка из «Моих»: общий {с['общий']}, «Мои» {с['мои']}, «{с['текст'][:120]}»")
    вёрстка(стр, н, "замок открыт, «Общие»")
    снимок(стр, f"open-{ш}{'-n' if ночь else ''}")
    стр.locator("#presetChipCard [data-act='lock']").click(); стр.wait_for_timeout(1200)
    if стр.evaluate(ВИД)["мои"]["выкл"]:
        плохо(f"{н} замок закрыт, а «Мои» по-прежнему недоступны")
    # ── «⋯» → снять с публикации ──
    стр.locator("#presetChipCard [data-act='more']").click(); стр.wait_for_timeout(250)
    меню = стр.evaluate("() => { const м = document.querySelector('#presetChipCard .pc-menu'); return м ? { текст: м.innerText.trim(), фокус: document.activeElement && document.activeElement.getAttribute('data-act') } : null; }")
    if not меню or меню["текст"] != "Снять с публикации" or меню["фокус"] != "unpub":
        плохо(f"{н} меню «⋯»: {меню}")
    вёрстка(стр, н, "меню «⋯»")
    стр.keyboard.press("Escape"); стр.wait_for_timeout(200)
    if стр.evaluate("() => !!document.querySelector('#presetChipCard .pc-menu') || !document.getElementById('presetChipCard').classList.contains('show')"):
        плохо(f"{н} Escape не закрыл одно меню «⋯» (или закрыл всю карточку)")
    стр.locator("#presetChipCard [data-act='more']").click(); стр.wait_for_timeout(200)
    стр.locator("#presetChipCard [data-act='unpub']").click(); стр.wait_for_timeout(250)
    пд = стр.evaluate("""() => { const к = document.getElementById('presetChipCard'), п = к.querySelector('.pc-conf');
      return п ? { текст: п.innerText, режим: !!к.querySelector('.pc-mode'), фокус: document.activeElement && document.activeElement.getAttribute('data-act') } : null; }""")
    if not пд or "Снять с публикации?" not in пд["текст"] or "ссылка для клиента сохранятся" not in пд["текст"].lower() or пд["режим"] or пд["фокус"] != "unpub-no":
        плохо(f"{н} подтверждение снятия: {пд}")
    вёрстка(стр, н, "подтверждение снятия")
    снимок(стр, f"confirm-{ш}{'-n' if ночь else ''}")
    стр.keyboard.press("Escape"); стр.wait_for_timeout(200)
    if стр.evaluate("() => !!document.querySelector('#presetChipCard .pc-conf') || !document.querySelector('#presetChipCard .pc-mode')"):
        плохо(f"{н} Escape не снял подтверждение")
    стр.locator("#presetChipCard [data-act='more']").click(); стр.wait_for_timeout(200)
    стр.locator("#presetChipCard [data-act='unpub']").click(); стр.wait_for_timeout(200)
    стр.locator("#presetChipCard [data-act='unpub-yes']").click(); стр.wait_for_timeout(1500)
    с = стр.evaluate(ВИД)
    if с["активный"] != ид or с["общий"] or с["надпись"] != "Мой пресет" or с["ещё"]:
        плохо(f"{н} после снятия с публикации: свой {с['активный']}, общий {с['общий']}, «{с['надпись']}», ⋯ {с['ещё']}")
    # ── чужой общий — серым, без «⋯» ──
    стр.evaluate("""() => { _sharedPresets.push({ short_code: '111222', id: '111222', name: 'Баня «Лейпциг» 5×7', author_name: 'Сергей Волков',
      author_id: 'u-другой', is_public: true, visibility: 'public', locked: true, created_at: '2026-09-22T13:05:00Z', updated_at: '2026-09-22T13:05:00Z', state: {} });
      openSharedPreset('111222'); }""")
    стр.wait_for_timeout(600); открыть(стр)
    с = стр.evaluate(ВИД)
    серый = "rgb(74, 77, 71)" if ночь else "rgb(210, 212, 207)"
    if с["рамка"] != серый or с["ещё"] or с["надзаг"].lower() != "общий пресет" or с["вкладки"] != 4:
        плохо(f"{н} чужой общий: рамка {с['рамка']}, ⋯ {с['ещё']}, «{с['надзаг']}», вкладок {с['вкладки']}")
    вёрстка(стр, н, "чужой общий")
    снимок(стр, f"other-{ш}{'-n' if ночь else ''}")
    # ── чужой неопубликованный, открытый по коду: облако, «Пресет · автор», замок
    # закрыт (Константин, 29.09.2026: «только для просмотра… иконка — облако,
    # просто подписано, чей») ──
    стр.evaluate("""() => { закрытьКарточкуЗначка(); _sharedPresets.push({ short_code: '365484', id: '365484', name: 'Фахверковая баня «Берлин» 9×5', author_name: 'Максим Григорьев',
      author_id: 'u-третий', is_public: false, locked: false, created_at: '2026-09-28T10:24:00Z', updated_at: '2026-09-28T10:24:00Z', state: {} });
      openSharedPreset('365484'); }""")
    стр.wait_for_timeout(600)
    пк = стр.evaluate("""() => { const з = document.getElementById('presetChip'), л = з.querySelector('.pc-lk');
      const д = л && л.querySelector('.lk-sh'); const кн = document.getElementById('presetsIco');
      return { надпись: (з.querySelector('.pc-lbl') || {}).textContent, облако: (з.querySelector('.pc-body svg') || {}).innerHTML.includes('M9.3 13.6'),
               закрыт: !!д && д.getAttribute('d').startsWith('M7.5 11'), выкл: !!л && л.disabled, кнопка: кн ? кн.innerHTML.includes('M9.3 13.6') : false }; }""")
    if not пк["надпись"].startswith("Пресет · ") or not пк["облако"] or not пк["закрыт"] or not пк["выкл"] or not пк["кнопка"]:
        плохо(f"{н} пресет по коду: не облако с подписью и закрытым замком: {пк}")
    открыть(стр)
    с = стр.evaluate(ВИД)
    if с["надзаг"].lower() != "пресет по коду" or "Открыт по коду — только просмотр" not in с["текст"] or с["ещё"]:
        плохо(f"{н} окно пресета по коду: «{с['надзаг']}», {с['текст'][:160]!r}")
    вёрстка(стр, н, "пресет по коду")
    снимок(стр, f"bycode-{ш}{'-n' if ночь else ''}")
    for о in [о for о in ошибки if "supabase.co" not in о][:3]:
        плохо(f"{н} ошибка страницы: {о[:160]}")
    стр.close()


def только_вёрстка(бр, порт, ш, в, ночь):
    н = f"[{ш}×{в}{' ночь' if ночь else ''}]"
    стр, ошибки = начать(бр, порт, ш, в, ночь)
    открыть(стр)
    for т, имя in (("p", "свой"), ("l", "журнал"), ("c", "проверка")):
        вкладка(стр, т); стр.wait_for_timeout(300)
        вёрстка(стр, н, имя)
    вкладка(стр, "p")
    стр.locator("#presetChipCard [data-act='publish']").click(); стр.wait_for_timeout(1500); открыть(стр)
    вёрстка(стр, н, "опубликован")
    стр.locator("#presetChipCard [data-act='more']").click(); стр.wait_for_timeout(200)
    стр.locator("#presetChipCard [data-act='unpub']").click(); стр.wait_for_timeout(250)
    вёрстка(стр, н, "подтверждение")
    снимок(стр, f"confirm-{ш}x{в}{'-n' if ночь else ''}")
    for о in [о for о in ошибки if "supabase.co" not in о][:3]:
        плохо(f"{н} ошибка страницы: {о[:160]}")
    стр.close()


def главная():
    с, порт = м.сервер()
    try:
        with sync_playwright() as pw:
            бр = pw.chromium.launch(executable_path=м.хром(), args=["--no-sandbox"])
            полный(бр, порт, 390, 844, False)
            полный(бр, порт, 1440, 900, True)
            for ш, в, ночь in ((390, 844, True), (1440, 900, False), (320, 640, False), (768, 1024, False), (390, 600, False)):
                только_вёрстка(бр, порт, ш, в, ночь)
            бр.close()
    finally:
        с.shutdown()
    if НАХОДКИ:
        print("НАХОДКИ:")
        for н in НАХОДКИ:
            print("  ✗", н)
        raise SystemExit(1)
    print("Чисто: у своего пресета — значок «Мой пресет» (облако, экран без связи, глобус у опубликованного — без замка, замок в «Общих») и карточка "
          "во вкладках; «Мои / Общие» в обе стороны, открытие замка из «Моих» переводит в «Общие»; «⋯» → подтверждение в карточке → "
          "снятие; журнал только этого пресета листается и ведёт в полный журнал с фильтром; проверка по чек-листу с переходом к разделу; "
          "чужой общий серым — на 320, 390, 768 и 1440, днём и ночью.")


if __name__ == "__main__":
    главная()
