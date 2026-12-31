// Проектирование. Состояние расчёта хранится в пресете, раскрытие списков — только в интерфейсе.
(() => {
  'use strict';
  const get = id => document.getElementById(id);
  const technologies = ['Клеёный брус','Каркас','Камень','Другая'];
  const kinds = ['Эскизный проект','Архитектурный проект','Конструктивный проект','Рабочий проект','Свой состав'];
  const sketchItems = [
    '3D-визуализация',
    'Посадка здания на участок с учётом расположения предполагаемого дома',
    'Эскиз',
    'Виды в перспективе',
    'План этажей, отделочный план и экспликация полов',
    'Разрезы и высотные отметки'
  ];
  const sections=[
   [kinds[1],'АР',[...sketchItems,
     'План кровли',
     'Послойный состав конструкций (пироги)',
     'Экспликация окон',
     'Спецификация применяемых отделочных материалов'
   ]],
   ['Конструктивный проект','КР',['План фундамента','Кладочный план с перемычками','План кровли (стропильная система)','Спецификация окон и дверей','Развёртка стен','Узлы и соединения','Спецификация материалов']],
   ['Разбрусовка','',['Пояснительная записка','Порядовые схемы (планы венцов)','Узлы и детали','Спецификация элементов','Монтажная схема']],
   ['Инженерные сети','ОВиВК',['Отопление (радиаторы и тёплые полы)','Водоснабжение','Вентиляция','Канализация (внутренние сети)','Котельная','Тепломеханическая схема','Ведомости оборудования']],
   ['Электрооборудование','ЭОМ',['Схема распределительного щита','План электрооборудования','План электроосвещения','Общий вид ЩР','Кабельный журнал','Спецификация электрооборудования и осветительных приборов']]
  ];
  // ЭП — самостоятельный проект. В пресетах он по-прежнему хранится без выбранных разделов АР/КР.
  const sketchIndex = sections.length;
  const parts = [...sections, [kinds[0], 'ЭП', sketchItems]];
  // ₽/м². У разбрусовки нет отдельной ставки, ЭП выбирается вместо разделов.
  const rates = {ЭП: 600, АР: 1000, КР: 500, ОВиВК: 500, ЭОМ: 500};
  const defaults = () => ({
    other: 'Баня', area: '64', technology: technologies[0],
    kind: kinds[3], selected: [0,1,2,3,4], override: null, rateKop: null, days: {}
  });
  let state = defaults(), initialized = false, menu = null;
  const expanded = new Set();
  function resetExpanded() {
    expanded.clear();
    if (state.kind === kinds[0]) expanded.add(sketchIndex);
  }
  // Сохраняем свободное название в формате, понятном прежним версиям.
  function snapshot() {
    const building = ['Баня','Дом'].includes(state.other) ? state.other : 'Другое';
    return {...state, building, selected: state.selected.slice(), days: {...state.days}};
  }
  const available = () => state.technology === technologies[0] ? [0,1,2,3,4] : [0,1,3,4];
  const isStandard = () => state.kind === kinds[3] && state.technology === technologies[0]
    && state.selected.length === 5;
  const parseArea = () => /^\d+([.,]\d{1,2})?$/.test(state.area.trim()) ? Number(state.area.replace(',','.')) : 0;
  const empty = () => state.kind !== kinds[0] && !state.selected.length;
  function calculatedRate() {
    if (state.kind === kinds[0]) return rates.ЭП;
    return state.selected.reduce((sum, i) => sum + (rates[sections[i][1]] ?? 0), 0);
  }
  function total() {
    const area = parseArea();
    if (!area || empty()) return 0;
    if (state.override !== null) return state.override;
    const rateKop = state.rateKop ?? calculatedRate() * 100;
    // Площадь в сотых м², цена в копейках. Округляем один раз, до целых рублей.
    const rubles = Math.round(Math.round(area * 100) * rateKop / 10000);
    return Number.isSafeInteger(rubles) ? rubles : 0;
  }
  function title() {
    const object = state.other.trim() || 'Объект';
    return [object, parseArea() ? parseArea().toLocaleString('ru-RU') + ' м²' : '', state.technology, state.kind].filter(Boolean).join(' · ');
  }
  function valid() {
    let warning, target;
    if (!state.other.trim()) {
      warning = 'Укажите название объекта.'; target = 'dpOther';
    } else if (!parseArea() || !total()) {
      warning = get('dpHint').textContent; target = !parseArea() ? 'dpArea' : empty() ? 'dpKind' : state.rateKop ? 'dpRate' : 'dpAmount';
    }
    if (!warning) return true;
    get(target).focus();
    if (typeof showToast === 'function') showToast(warning);
    return false;
  }

  // Общие классы меню калькулятора. Клавиатурный фокус всегда остаётся на кнопке.
  const arrow = '<svg aria-hidden="true" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="m5 9 7 7 7-7"/></svg>';
  function selectField(key, label, values) {
    const options = values.map((v, i) => '<div class="custom-select-option" role="option" id="'+key+i+'">'+v+'</div>');
    return '<div class="field"><label id="'+key+'Label" for="'+key+'">'+label+'</label><div class="custom-select-wrap">'+
      '<button type="button" id="'+key+'" class="custom-select-trigger" role="combobox" aria-expanded="false" aria-controls="'+key+'List" aria-haspopup="listbox" aria-labelledby="'+key+'Label"><span></span>'+arrow+'</button>'+
      '<div id="'+key+'List" role="listbox" aria-labelledby="'+key+'Label" class="custom-select-dropdown">'+options.join('')+'</div></div></div>';
  }
  function bindMenu(key, values, prop) {
    const trigger = get(key), list = get(key+'List'), wrap = trigger.parentElement;
    const items = Array.from(list.children);
    let cursor;
    function sync() {
      trigger.firstElementChild.textContent = state[prop];
      items.forEach((el, i) => {
        const selected = state[prop] === values[i];
        el.setAttribute('aria-selected', String(selected));
        el.classList.toggle('selected', selected);
      });
    }
    function close() {
      trigger.setAttribute('aria-expanded', 'false');
      trigger.removeAttribute('aria-activedescendant');
      wrap.classList.remove('open');
      menu = null;
    }
    function position() {
      const rect = trigger.getBoundingClientRect(), vv = window.visualViewport;
      const top = vv?.offsetTop || 0;
      const above = rect.top - top - 12, below = top + (vv?.height || innerHeight) - rect.bottom - 12;
      const up = below < Math.min(280, list.scrollHeight+2) && above > below;
      list.style.top = up ? 'auto' : 'calc(100% + 4px)';
      list.style.bottom = up ? 'calc(100% + 4px)' : 'auto';
      list.style.maxHeight = Math.max(48, Math.min(280, up ? above : below)) + 'px';
    }
    function mark(i, keyboard) {
      cursor = i;
      items.forEach((el, j) => el.classList.toggle('dp-key', keyboard && j === i));
      const el = items[i];
      trigger.setAttribute('aria-activedescendant', el.id);
      if (el.offsetTop < list.scrollTop) list.scrollTop = el.offsetTop;
      if (el.offsetTop + el.offsetHeight > list.scrollTop + list.clientHeight) list.scrollTop = el.offsetTop + el.offsetHeight - list.clientHeight;
    }
    function open(keyboard) {
      menu?.close();
      menu = {wrap, close, position};
      wrap.classList.add('open');
      trigger.setAttribute('aria-expanded', 'true');
      position();
      mark(values.indexOf(state[prop]), keyboard);
    }
    function choose(i) {
      close();
      trigger.focus({preventScroll:true});
      if (values[i] === state[prop]) return;
      state[prop] = values[i];
      state.selected = [[], [0], [1], available(), available().filter(j => state.selected.includes(j))][kinds.indexOf(state.kind)];
      resetExpanded();
      changed();
    }
    items.forEach((el, i) => el.onclick = () => choose(i));
    trigger.onclick = () => menu?.wrap === wrap ? close() : open(false);
    trigger.onkeydown = e => {
      const k = e.key, active = menu?.wrap === wrap;
      if (k === 'Tab') { if (active) close(); return; }
      if (!['Escape','Enter',' ','ArrowDown','ArrowUp','Home','End'].includes(k) || (k === 'Escape' && !active)) return;
      e.preventDefault(); e.stopPropagation();
      if (k === 'Escape') return close();
      if (!active) return open(true);
      if (k === 'Enter' || k === ' ') return choose(cursor);
      const index = k === 'Home' ? 0 : k === 'End' ? items.length-1 : cursor + (k === 'ArrowUp' ? -1 : 1);
      if (items[index]) mark(index, true);
    };
    return sync;
  }

  let syncTechnology, syncKind;
  function renderSections() {
    const sketch = state.kind === kinds[0];
    const all = available();
    get('dpCounter').textContent = sketch ? 'Состав проекта' : 'Разделы · '+state.selected.length+' из '+all.length;
    get('dpExpand').hidden = sketch;
    get('dpExpand').textContent = all.every(i => expanded.has(i)) ? 'Свернуть все' : 'Раскрыть все';
    parts.forEach((_, i) => {
      const row = get(i === sketchIndex ? 'dpSketch' : 'dpSection'+i);
      row.hidden = sketch ? i !== sketchIndex : !all.includes(i);
      if (i !== sketchIndex) row.querySelector('input').checked = state.selected.includes(i);
      row.querySelector('button').setAttribute('aria-expanded', String(expanded.has(i)));
      row.querySelector('ul').hidden = !expanded.has(i);
    });
  }
  // Срок принадлежит составу этапа, а не его месту в списке.
  function renderStages() {
    const steps = [], has = i => state.selected.includes(i);
    if (state.kind === kinds[0]) steps.push(['sketch', kinds[0], '', null]);
    if (has(0)) steps.push(['ar', sections[0][0], 'С даты подписания договора', 20]);
    const kr = [1,2].filter(has), eng = [3,4].filter(has);
    if (kr.length) steps.push([kr.length === 2 ? 'kr' : has(1) ? 'structure' : 'timber',
      kr.length === 2 ? 'КР и разбрусовка' : sections[kr[0]][0], has(0) ? 'После готовности АР' : '', kr.length === 2 ? 25 : null]);
    if (eng.length) steps.push([eng.length === 2 ? 'eng' : has(3) ? 'networks' : 'electric',
      eng.map(i => sections[i][1]).join(' и '), 'Внутренние сети', eng.length === 2 ? 20 : null]);
    get('dpSteps').innerHTML = steps.map(([key, name, desc, days], i) =>
      '<div class="dp-step"><span>0'+(i+1)+'</span><div>'+name+(desc ? '<small>'+desc+'</small>' : '')+'</div>'+
      '<label><input class="pp-pct" data-stage="'+key+'" data-default="'+(days ?? '')+'" aria-label="'+name+', рабочих дней" '+
      'type="text" inputmode="numeric" autocomplete="off" placeholder="—" value="'+(state.days[key] ?? days ?? '')+'">раб. дн.</label></div>').join('');
    get('dpTerm').textContent = steps.length ? 'Время на согласование заказчиком не входит в срок проектирования.' : 'Этапы и сроки пока не определены.';
  }
  function renderPrice(editing = null) {
    const price = total(), area = parseArea(), amount = get('dpAmount'), rate = get('dpRate');
    const autoRate = calculatedRate();
    const perMeter = state.rateKop !== null ? state.rateKop / 100
      : !price || !area ? null : state.override ? price / area : autoRate;
    const rateText = perMeter?.toLocaleString('ru-RU', {maximumFractionDigits:2}) ?? '';
    if (editing !== amount) amount.value = price ? price.toLocaleString('ru-RU') : '';
    if (editing !== rate) rate.value = rateText;
    amount.disabled = rate.disabled = !area || empty();
    get('dpArea').setAttribute('aria-invalid', String(!area));
    get('dpHint').textContent = !area ? 'Введите площадь больше нуля, до двух знаков после запятой.'
      : empty() ? 'Выберите хотя бы один раздел.'
      : state.rateKop && !price ? 'Проверьте ставку. Итог должен быть положительной суммой в целых рублях.'
      : state.override ? 'Стоимость проекта зафиксирована.'
      : price ? area.toLocaleString('ru-RU') + ' м² × ' + rateText + ' ₽/м²'
      : 'Укажите цену за м² или стоимость проекта.';
    get('dpAuto').hidden = !(state.override || state.rateKop) || !area || !autoRate;
  }
  function bindNumbers(root) {
    const field = el => el.id === 'dpAmount' || el.id === 'dpRate' || el.hasAttribute('data-stage');
    root.addEventListener('focusin', e => {
      if (field(e.target)) e.target.select();
    });
    root.addEventListener('keydown', e => {
      if (field(e.target) && e.key === 'Enter') {
        e.preventDefault();
        e.target.blur();
      }
    });
    root.addEventListener('input', e => {
      const input = e.target;
      if (!field(input)) return;
      const raw = input.value.replace(/\s/g, '');
      const rate = input.id === 'dpRate';
      const value = rate ? Math.round(Number(raw.replace(',', '.')) * 100) : Number(raw);
      const validFormat = rate ? /^\d+([.,]\d{0,2})?$/.test(raw) : /^\d+$/.test(raw);
      const invalid = raw !== '' && (!validFormat || !Number.isSafeInteger(value) || value <= 0);
      input.setAttribute('aria-invalid', String(invalid));
      if (invalid) return;
      if (rate || input.id === 'dpAmount') {
        if (!rate) fmtInput(input);
        state.rateKop = rate && raw ? value : null;
        state.override = !rate && raw ? value : null;
        renderPrice(input);
        designChanged();
      } else {
        if (raw) state.days[input.dataset.stage] = +raw;
        else delete state.days[input.dataset.stage];
        пометитьПресетГрязным();
      }
    });
    root.addEventListener('focusout', e => {
      const input = e.target;
      if (!field(input)) return;
      if (input.getAttribute('aria-invalid') === 'true') {
        input.removeAttribute('aria-invalid');
        showToast(input.id === 'dpRate' ? 'Введите цену больше нуля, до двух знаков после запятой' : 'Введите целое число больше нуля');
      }
      if (input.id === 'dpAmount' || input.id === 'dpRate') renderPrice();
      else input.value = state.days[input.dataset.stage] ?? input.dataset.default;
    });
  }
  function render() {
    syncTechnology();
    syncKind();
    renderSections();
    renderStages();
    renderPrice();
  }
  function changed() {
    state.override = state.rateKop = null;
    render();
    designChanged(true);
  }
  function restore(saved, savedTotal) {
    if (!initialized) init();
    menu?.close();
    state = defaults();
    if (saved && typeof saved === 'object') {
      // У старого пресета «Дом»/«Баня» важнее оставшегося скрытого поля «Другое».
      if (saved.building === 'Дом' || saved.building === 'Баня') state.other = saved.building;
      else if (typeof saved.other === 'string') state.other = saved.other.slice(0,100);
      if (technologies.includes(saved.technology)) state.technology = saved.technology;
      if (kinds.includes(saved.kind)) state.kind = saved.kind;
      state.area = String(saved.area ?? '').slice(0,8);
      state.selected = [[], [0], [1], available(), available().filter(i => Array.isArray(saved.selected) && saved.selected.includes(i))][kinds.indexOf(state.kind)];
      for (const key of ['ar','kr','eng','structure','timber','networks','electric','sketch']) {
        if (Number.isSafeInteger(saved.days?.[key]) && saved.days[key] > 0) state.days[key] = saved.days[key];
      }
      if (Number.isSafeInteger(saved.override) && saved.override > 0) state.override = saved.override;
      else if (Number.isSafeInteger(saved.rateKop) && saved.rateKop > 0) state.rateKop = saved.rateKop;
      // Открытие пресета по старому тарифу не должно менять договор и платежи.
      else if (Number.isSafeInteger(savedTotal) && savedTotal > 0 && savedTotal !== total()) state.override = savedTotal;
    }
    resetExpanded();
    get('dpArea').value = state.area;
    get('dpOther').value = state.other;
    render();
  }
  function init() {
    if (initialized) return;
    const root = get('designParameters'), stages = get('designStages');
    if (!root || !stages) return;
    initialized = true;
    const style = document.createElement('style');
    style.textContent = styles;
    document.head.append(style);
    const rows = parts.map(([name, code, list], index) => {
      const sketch = index === sketchIndex;
      const label = sketch ? '' : '<label><input type="checkbox" data-section="'+index+'">'+name+'</label>';
      return '<div class="dp-part" id="'+(sketch ? 'dpSketch' : 'dpSection'+index)+'"><div>'+label+
        '<button type="button" aria-label="Состав: '+name+'" aria-controls="dpList'+index+'" data-open="'+index+'">'+
        (sketch ? '<span>'+name+'</span>' : '')+(code ? code+' · ' : '')+list.length+arrow+'</button></div>'+
        '<ul hidden id="dpList'+index+'">'+list.map(t => '<li>'+t+'</li>').join('')+'</ul></div>';
    });
    root.innerHTML =
      '<div class="card-title"><span class="dot"></span>Параметры проекта</div>'+
      '<div class="field" id="dpOtherRow"><label for="dpOther">Название</label><input type="text" id="dpOther" maxlength="100" placeholder="Укажите объект"></div>'+
      '<div class="field"><label for="dpArea">Площадь</label><div class="dp-unit"><input id="dpArea" type="text" inputmode="decimal" maxlength="8" autocomplete="off" aria-label="Общая площадь, м²" aria-describedby="dpHint"><span>м²</span></div></div>'+
      selectField('dpTechnology', 'Технология', technologies)+selectField('dpKind', 'Проект', kinds)+
      '<div class="dp-bar"><span id="dpCounter"></span><button type="button" class="dp-link" id="dpExpand"></button></div>'+
      '<div id="dpParts">'+rows.join('')+'</div>'+
      '<label class="dp-price dp-rate"><span>Цена за м²</span><strong>'+
      '<input type="text" inputmode="decimal" autocomplete="off" aria-label="Цена за м², ₽" aria-describedby="dpHint" id="dpRate" class="pp-amt" placeholder="Ставка">₽</strong></label>'+
      '<label class="dp-price"><span>Стоимость проекта</span><strong id="dpPrice">'+
      '<input type="text" inputmode="numeric" autocomplete="off" aria-label="Стоимость проекта, ₽" aria-describedby="dpHint" id="dpAmount" class="pp-amt" placeholder="Сумма">₽</strong></label>'+
      '<p id="dpHint" class="dp-note"></p><button type="button" class="dp-link" id="dpAuto" hidden>Вернуть расчётную стоимость</button>';
    stages.innerHTML =
      '<div class="card-title"><span class="dot"></span>Этапы проектирования</div>'+
      '<div id="dpSteps"></div><p id="dpTerm" class="dp-note"></p>'+
      '<button type="button" class="dp-primary" id="dpSave">Сохранить пресет</button>';
    bindNumbers(root);
    bindNumbers(stages);
    get('dpAuto').onclick = () => {
      state.override = state.rateKop = null;
      renderPrice();
      designChanged();
      get('dpAmount').focus();
    };
    get('dpSave').onclick = () => { if (valid()) designSave(); };
    get('dpArea').oninput = e => {
      state.area = e.target.value;
      state.override = null;
      renderPrice();
      designChanged(state.rateKop === null);
    };
    get('dpOther').oninput = e => { state.other = e.target.value; designChanged(); };
    get('dpParts').onchange = e => {
      const checked = new Set(state.selected), index = +e.target.dataset.section;
      if (e.target.checked) checked.add(index); else checked.delete(index);
      state.selected = available().filter(i => checked.has(i));
      state.kind = kinds[checked.size === available().length ? 3 :
        checked.size === 1 && checked.has(0) ? 1 : checked.size === 1 && checked.has(1) ? 2 : 4];
      changed();
    };
    get('dpParts').onclick = e => {
      const button = e.target.closest('button');
      if (!button) return;
      const index = +button.dataset.open;
      if (expanded.has(index)) expanded.delete(index); else expanded.add(index);
      renderSections();
    };
    get('dpExpand').onclick = () => {
      const all = available(), collapse = all.every(i => expanded.has(i));
      expanded.clear();
      if (!collapse) all.forEach(i => expanded.add(i));
      renderSections();
    };
    syncTechnology = bindMenu('dpTechnology', technologies, 'technology');
    syncKind = bindMenu('dpKind', kinds, 'kind');
    const dismiss = e => { if (menu && !menu.wrap.contains(e.target)) menu.close(); };
    document.addEventListener('pointerdown', dismiss, true);
    document.addEventListener('focusin', dismiss);
    document.addEventListener('click', dismiss, true);
    window.addEventListener('resize', () => menu?.position());
    window.visualViewport?.addEventListener('resize', () => menu?.position());
    restore();
  }
  const styles = `
  :is(#designParameters,#designStages){
    --dp-ink:var(--bl-ink,var(--black));--dp-muted:var(--bl-ink3,var(--gray));
    --dp-rule:var(--bl-rule,color-mix(in srgb,var(--black) 14%,transparent));
    --dp-line:var(--bl-rule2,color-mix(in srgb,var(--black) 24%,transparent));
    --dp-accent:var(--bl-acc,var(--green-dark));color:var(--dp-ink);min-width:0;
  }
  body.dark :is(#designParameters,#designStages){--dp-accent:var(--bl-acc,var(--green-pale))}
  :is(#designParameters,#designStages) :focus-visible{outline:2px solid var(--dp-accent);outline-offset:2px}
  #designParameters .field input:focus-visible{outline:none}
  #designParameters [hidden]{display:none!important}
  #designParameters .custom-select-trigger{
    width:100%;height:auto;min-height:44px;text-align:left;gap:6px;line-height:1.35;overflow-wrap:anywhere;
  }
  body.ui-blank #designParameters .custom-select-trigger{padding:6px 4px 6px 2px}
  #designParameters .custom-select-trigger svg,#dpParts button svg{opacity:.65;flex:none;transition:transform .15s}
  #designParameters [aria-expanded=true] svg{transform:rotate(180deg)}
  #designParameters .custom-select-option{min-height:44px;overflow-wrap:anywhere}
  #designParameters .custom-select-dropdown{overscroll-behavior:contain}
  #designParameters .dp-key{outline:2px solid var(--dp-accent);outline-offset:-2px}
  #designParameters .dp-unit{position:relative;min-width:0}
  #designParameters #dpArea{padding-right:40px;min-height:44px}
  #designParameters .dp-unit span{position:absolute;right:10px;top:50%;transform:translateY(-50%);font-size:.82rem;color:var(--dp-muted);pointer-events:none}
  .dp-bar,.dp-price,.dp-part>div,.dp-part label,.dp-part button,.dp-step{display:flex;align-items:center;gap:8px}
  .dp-bar{margin:14px 0 2px;justify-content:space-between}
  #dpCounter{font-size:.7rem;font-weight:500;letter-spacing:.09em;text-transform:uppercase;color:var(--dp-muted)}
  #designParameters .dp-link,.dp-part button{background:none;border:0;font:500 .82rem 'Geologica',sans-serif;color:var(--dp-accent);padding:0;cursor:pointer;min-height:44px}
  #designParameters .dp-link:disabled{opacity:.55;cursor:default}
  #designParameters .dp-link:enabled:hover{text-decoration:underline}
  .dp-part,.dp-step{border-bottom:1px solid var(--dp-rule)}
  .dp-part>div{min-height:49px}
  .dp-part label,#dpSketch button span{cursor:pointer;flex:1;font-size:.86rem;font-weight:500;line-height:1.35;overflow-wrap:anywhere}
  .dp-part label{min-height:44px}
  #dpSketch button{width:100%;text-align:left}
  #dpSketch button span{color:var(--dp-ink)}
  #dpSketch ul{padding-left:18px}
  .dp-part button{font-size:.76rem;font-weight:400;color:var(--dp-muted);min-width:44px;justify-content:flex-end;gap:5px}
  .dp-part input{appearance:none;width:17px;height:17px;border:1px solid var(--dp-line);margin:0;border-radius:4px;flex:none;display:grid;place-items:center;cursor:pointer}
  .dp-part input:checked{background:var(--dp-accent);border-color:var(--dp-accent)}
  .dp-part input:checked:before{content:'';width:5px;height:9px;border:solid var(--card-bg);border-width:0 2px 2px 0;transform:translateY(-1px) rotate(43deg)}
  .dp-part ul{margin:0;padding:4px 6px 14px 42px;font-size:.82rem;line-height:1.45;overflow-wrap:anywhere}
  .dp-part li{padding:3px 0}
  .dp-part li::marker{color:var(--dp-accent)}
  .dp-price{margin:14px 0 6px;font-size:.88rem;align-items:baseline}
  .dp-price:before{content:"";order:1;flex:1;align-self:center;border-bottom:2px dotted var(--dp-line);margin-top:12px}
  /* Ширина поля и место под ₽ одинаковы при разных шрифтах ставки и итога. */
  .dp-price strong{order:2;flex:0 0 min(11.5rem,48%);display:grid;grid-template-columns:minmax(0,1fr) 1rem;align-items:baseline;text-align:right;gap:4px;font:600 1.15rem 'Unbounded',sans-serif;letter-spacing:-.02em;min-width:0}
  .dp-price.dp-rate strong{font:500 1rem 'Geologica',sans-serif;letter-spacing:normal}
  .dp-rate + .dp-price{margin-top:0}
  #designParameters :is(#dpAmount,#dpRate){font:inherit;letter-spacing:inherit;min-width:0;width:100%;min-height:44px}
  #designStages [data-stage]{width:3.3em!important;min-height:44px;text-align:center;font-size:16px}
  #designParameters :is(#dpAmount,#dpRate)[aria-invalid=true],#designStages [data-stage][aria-invalid=true]{border-color:var(--red,#c34f44)}
  .dp-note,.dp-step small{color:var(--dp-muted);font-size:.76rem;line-height:1.5}
  .dp-note{margin:6px 0 10px}
  #designStages{margin-top:24px;border-top:1px solid var(--dp-rule);padding-top:24px}
  .dp-step{align-items:baseline;gap:10px;padding:13px 0;font-size:.86rem;line-height:1.35}
  .dp-step span{color:var(--dp-accent);font:600 .81rem 'Unbounded',sans-serif}
  .dp-step div{min-width:0;overflow-wrap:anywhere}
  .dp-step small{display:block;margin-top:4px}
  .dp-step label{display:flex;align-items:baseline;gap:5px;margin-left:auto;white-space:nowrap;font-weight:500;color:var(--dp-muted)}
  .dp-primary{display:block;width:100%;min-height:44px;cursor:pointer;border:0;border-radius:8px;background:var(--dp-accent);color:var(--card-bg);font:550 .9rem 'Geologica',sans-serif;margin-top:16px}
  .dp-primary:hover{filter:brightness(1.06)}
  @media(max-width:950px){
    .dp-price{font-size:.8rem}.dp-price strong{font-size:1rem;flex-basis:min(9.5rem,48%)}
    .dp-part label,#dpSketch button span,.dp-step{font-size:.81rem}
    .dp-part>div{gap:4px}
    .dp-part button{gap:2px}
  }
  @media(max-width:370px){
    .dp-part label,#dpSketch button span,.dp-step{font-size:.77rem}
    .dp-part button{font-size:.7rem}
    .dp-step{gap:6px}
  }
  `;
  window.DesignParams = {init, snapshot, restore, reset: () => restore(), total, title, valid, isStandard};
})();
