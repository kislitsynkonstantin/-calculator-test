// Личная адресная книга в этом браузере. В расчёт попадают только
// идентификатор и обычный снимок реквизитов, а не содержимое справочника.
(() => {
  'use strict';
  const el = id => document.getElementById(id);
  const fields = ['clientName', 'cdPhone', 'cdEmail', 'cdRegAddress', 'cdBirthDate',
    'cdPassport', 'cdPassportDate', 'cdPassportIssuer', 'cdPassportCode'];
  const customer = () => Object.fromEntries(fields.map(k => [k, el(k).value.trim()]));
  const digits = s => s.replace(/\D/g, '').replace(/^8(?=\d{10}$)/, '7');
  const who = () => typeof _sbUser !== 'undefined' && _sbUser?.id || null;
  const editable = () => who() && !el('clientName').disabled && !el('clientName').readOnly &&
    !договорПодписан() && (!расчётТолькоДляЧтения() || можноПравитьДанныеОбщего());
  const storageKey = () => 'bmsk.contacts.v1.' + who();
  const icons = {
    book:'<rect x="5" y="3" width="16" height="18" rx="2"/><path d="M3 7h4M3 12h4M3 17h4M9 17c0-4 8-4 8 0"/><circle cx="13" cy="9" r="2.4"/>',
    close:'<path d="m5 5 14 14M19 5 5 19"/>', check:'<path d="m4 12 5 5L20 6"/>',
    next:'<path d="m9 6 6 6-6 6"/>', back:'<path d="m15 6-6 6 6 6"/>',
    add:'<path d="M5 12h14M12 5v14"/>', search:'<circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/>',
    email:'<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m4 7 8 6 8-6"/>',
    phone:'<path d="M7 3H4a2 2 0 0 0-2 2c1 9 8 16 17 17a2 2 0 0 0 2-2v-3l-5-2-2 2a17 17 0 0 1-7-7l2-2Z"/>',
    edit:'<path d="m15 5 4 4M4 16 17 3l4 4-13 13-5 1Z"/>'
  };
  const icon = name => `<svg aria-hidden="true" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${icons[name]}</svg>`;
  const esc = s => String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
  let dialog, link = null, baseline, owner, fromContract, query, saved;
  function read() {
    if (!who()) return [];
    const list = JSON.parse(localStorage.getItem(storageKey()) || '[]');
    if (!Array.isArray(list) || !list.every(c => c && typeof c.id === 'string' &&
        fields.every(k => typeof c[k] === 'string'))) throw Error('Некорректный формат контактов');
    return list;
  }
  function guard(fn) {
    return () => {
      if (owner !== who() || !editable()) { dialog.close(); return; }
      try { fn(); }
      catch (err) {
        const note = dialog.open ? el('dcError') : el('dcNotice');
        note.textContent = 'Не удалось открыть или сохранить контакты. Проверьте хранилище браузера.';
        if (!dialog.open && !fromContract) showToast(note.textContent);
      }
    };
  }
  const samePerson = (a,b) => a.clientName === b.clientName && digits(a.cdPhone) === digits(b.cdPhone);
  function restore(id) {
    if (dialog?.open) dialog.close();
    owner = who();
    link = typeof id === 'string' && id || null;
    baseline = customer();
    saved = null;
    if (el('dcNotice')) el('dcNotice').textContent = '';
    sync();
  }
  function snapshot() {
    if (owner !== who() || (link && !samePerson(customer(), baseline))) link = null;
    return link;
  }
  function sync() {
    if (!dialog) return;
    if (owner !== who()) { restore(null); return; }
    const current = customer();
    el('dcClient').value = el('clientName').value;
    const id = snapshot();
    let local = false;
    if (id) {
      try { local = read().some(c => c.id === id); } catch {}
    }
    el('dcAttached').hidden = !local;
    const store = el('dcStore');
    if (saved && fields.some(k => current[k] !== saved[k])) {
      saved = null;
      el('dcNotice').textContent = '';
    }
    store.disabled = !!saved;
    store.innerHTML = saved ? icon('check') + 'Контакт сохранён' : local ? 'Обновить контакт' : icon('add') + 'Добавить в контакты';
  }
  function choose(c) {
    for (const k of fields) el(k).value = c[k];
    restore(c.id);
    el('clientName').dispatchEvent(new Event('input', {bubbles:true}));
    onContractDataInput();
    if (!fromContract) showToast('Контакт выбран. Сохраните пресет, чтобы он появился в карточке заказчика.');
  }
  function save(data, id, note, done) {
    const email = document.createElement('input');
    email.type = 'email'; email.value = data.cdEmail;
    if (!data.clientName || digits(data.cdPhone).length < 7 || !email.checkValidity()) {
      note.textContent = 'Проверьте имя, телефон и формат почты.';
      return;
    }
    const contacts = read();
    const previous = contacts.find(c => c.id === id);
    const duplicate = contacts.find(c => c !== previous && digits(c.cdPhone) === digits(data.cdPhone));
    if (duplicate) {
      note.innerHTML = 'Этот номер уже сохранён. <button type="button">Открыть контакт</button>';
      note.querySelector('button').onclick = guard(() => profile(duplicate));
      return;
    }
    const person = {id:previous?.id || crypto.randomUUID(), ...data};
    localStorage.setItem(storageKey(), JSON.stringify([person, ...contacts.filter(c => c !== previous)]));
    done(person);
  }
  function show(title, html) {
    dialog.innerHTML = `<header><h2 id="dcTitle">${title}</h2><button type="button" id="dcClose" class="ovl-x" aria-label="Закрыть"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg></button></header>${html}<div id="dcError" role="status"></div>`;
    el('dcClose').onclick = () => dialog.close();
    if (!dialog.open) dialog.showModal();
    dialog.scrollTop = 0;
    dialog.focus({preventScroll:true});
  }
  const avatar = c => '<span class="dc-avatar" aria-hidden="true">' + esc(c.clientName.split(/\s+/).slice(0,2).map(t => t[0]).join('').toUpperCase()) + '</span>';
  function related() {
    const grouped = new Map();
    for (const [id, p] of Object.entries(loadAllPresets())) {
      const key = p?.state?.contactId;
      if (!key) continue;
      if (!grouped.has(key)) grouped.set(key, []);
      grouped.get(key).push({id, p});
    }
    return grouped;
  }
  function directory() {
    const list = read(), records = related();
    show('Контакты', (fromContract ? `<button id="dcResume">${icon('back')}К данным договора</button>` : '') +
      `<label class="dc-search">${icon('search')}<input id="dcSearch" type="search" aria-label="Поиск контакта" placeholder="ФИО, телефон или почта" autocomplete="off"></label>
      <div class="dc-minor"><span id="dcCount" aria-live="polite"></span>Пресеты</div><div id="dcList"></div>
      <button class="dc-primary" id="dcAdd">${icon('add')}Новый контакт</button>`);
    if (fromContract) el('dcResume').onclick = () => dialog.close();
    el('dcAdd').onclick = guard(() => edit(null));
    const input = el('dcSearch');
    input.value = query;
    input.oninput = () => {
      query = input.value;
      const q = query.trim().toLowerCase(), n = digits(q);
      const people = list.filter(c => (c.clientName + ' ' + c.cdEmail).toLowerCase().includes(q) || (n && digits(c.cdPhone).includes(n)));
      el('dcCount').textContent = 'Заказчики · ' + people.length;
      el('dcList').innerHTML = people.map(c => `<button class="dc-person">${avatar(c)}<span><strong>${esc(c.clientName)}</strong><small>${esc(c.cdPhone)}</small></span><span class="dc-count">${records.get(c.id)?.length || 0}</span>${icon('next')}</button>`).join('') || '<p>Совпадений нет. Проверьте запрос или создайте контакт.</p>';
      dialog.querySelectorAll('.dc-person').forEach((btn,i) => btn.onclick = guard(() => profile(people[i])));
    };
    input.oninput();
  }
  function profile(c) {
    const rows = related().get(c.id) || [];
    const types = {design:'Проектирование', steam:'Парная', frame:'Каркас', glulam:'Клеёный брус', stone:'Камень'};
    show('Карточка контакта', `<div class="dc-between"><button id="dcBack">${icon('back')}Контакты</button><button id="dcEdit">${icon('edit')}Изменить</button></div>
      <div class="dc-identity">${avatar(c)}<span><strong>${esc(c.clientName)}</strong><small>Заказчик</small></span></div>
      <div class="dc-line">${icon('phone')}${esc(c.cdPhone)}</div><div class="dc-line">${icon('email')}${esc(c.cdEmail || 'Почта не указана')}</div>
      <div class="dc-minor">Связанные пресеты · ${rows.length}</div>
      ${rows.map(({p}) => `<button class="dc-related"><span>${esc(types[p.state.tech] || 'Расчёт')}<small>${esc(p.name)}</small></span><b>Открыть</b></button>`).join('') || '<p>После сохранения расчёта он появится здесь.</p>'}
      <button class="dc-primary" id="dcChoose">${fromContract ? 'Выбрать для договора' : 'Подставить в реквизиты'}</button>`);
    el('dcBack').onclick = guard(directory);
    el('dcEdit').onclick = guard(() => edit(c));
    el('dcChoose').onclick = guard(() => choose(c));
    dialog.querySelectorAll('.dc-related').forEach((btn,i) => btn.onclick = guard(() => {
      dialog.close();
      if (fromContract) closeContractDataModal();
      loadPreset(rows[i].id);
    }));
  }
  function edit(person) {
    const data = person || (link ? {} : customer());
    show(person ? 'Изменить контакт' : 'Новый контакт', `
      <div class="dc-tools">
        <button id="dcBack">${icon('back')}${person ? 'К карточке' : 'Контакты'}</button>
        <button type="button" class="cd-passport-btn" id="dcScan">${el('cdPassportBtn').querySelector('svg').outerHTML}Загрузить паспорт</button>
        <input type="file" id="dcFile" accept="image/*" hidden>
      </div>
      <form id="dcForm" autocomplete="off" novalidate>
        <div class="dc-fields">
          <div class="dc-pair">
            <label>Телефон<input name="cdPhone" id="dcPhone" type="tel" placeholder="+7 999 123 45 67"></label>
            <label>E-mail<input name="cdEmail" id="dcEmail" type="email" placeholder="client@mail.ru"></label>
          </div>
          <label>Адрес регистрации (с индексом)<input name="cdRegAddress" id="dcRegAddress" placeholder="123456, г. Москва, ул. Ленина, д. 1, кв. 10"></label>
          <div class="dc-dates">
            <label>Дата рождения<input name="cdBirthDate" id="dcBirthDate" type="date"></label>
            <label>Паспорт серия+номер<input name="cdPassport" id="dcPassport" inputmode="numeric" placeholder="0000 000000"></label>
            <label>Когда выдан<input name="cdPassportDate" id="dcPassportDate" type="date"></label>
          </div>
          <div class="dc-issuer">
            <label>Кем выдан<textarea name="cdPassportIssuer" id="dcPassportIssuer" rows="2" placeholder="ОВД района ..."></textarea></label>
            <label>Код подразделения<input name="cdPassportCode" id="dcPassportCode" inputmode="numeric" placeholder="000-000"></label>
          </div>
          <label>ФИО заказчика<input name="clientName" id="dcName" placeholder="Фамилия Имя Отчество"></label>
        </div>
        <footer>
          <p>${person ? 'Данные в сохранённых пресетах останутся прежними.' : 'Контакт доступен только в вашем профиле в этом браузере.'}</p>
          <button class="dc-primary" type="submit">Сохранить контакт</button>
        </footer>
      </form>`);
    const form = el('dcForm'), input = key => form.elements.namedItem(key);
    const note = el('dcError');
    form.querySelector('footer').prepend(note);
    el('dcBack').onclick = guard(() => person ? profile(person) : directory());
    for (const key of fields) input(key).value = data[key] || '';
    for (const [key, mask] of Object.entries({clientName:безЦифр, cdPhone:maskPhone, cdPassport:maskPassport, cdPassportCode:maskPassportCode})) {
      input(key).oninput = e => mask(e.target);
    }
    const scan = el('dcScan'), file = el('dcFile'), submit = form.querySelector('[type=submit]');
    scan.onclick = guard(() => file.click());
    // В адресной книге снимок только распознаётся. Не отправляем его в чат открытого расчёта.
    file.onchange = async () => {
      const image = file.files[0];
      file.value = '';
      if (!image || !form.isConnected || owner !== who() || !editable()) return;
      if (!image.type.startsWith('image/')) { note.textContent = 'Выберите фото или скан паспорта.'; return; }
      scan.disabled = submit.disabled = true;
      form.querySelector('.dc-fields').inert = true;
      note.textContent = 'Распознаю паспорт…';
      try {
        const result = await распознатьПаспорт(image);
        if (!dialog.open || !form.isConnected || owner !== who() || !editable()) return;
        const info = result && заполнитьИзПаспорта(result, input);
        note.textContent = info?.заполнено.length
          ? 'Сверьте данные с паспортом перед сохранением.' + (info.очищено.length ? ' Заполните вручную поля, которые не удалось прочитать.' : '')
          : 'Паспорт не распознан. Выберите другой снимок или заполните поля вручную.';
      } catch {
        note.textContent = 'Не удалось распознать паспорт. Заполните поля вручную.';
      } finally {
        form.querySelector('.dc-fields').inert = false;
        scan.disabled = submit.disabled = false;
      }
    };
    form.onsubmit = e => {
      e.preventDefault();
      if (submit.disabled) return;
      const values = Object.fromEntries(fields.map(k => [k, input(k).value.trim()]));
      guard(() => save(values, person?.id, note, profile))();
    };
  }
  function init() {
    if (dialog) return;
    const input = el('clientName');
    const style = document.createElement('style');
    style.textContent = `
      .dc-wrap {position:relative;min-width:0;flex:1}
      .dc-wrap #clientName {padding-right:45px!important;min-height:44px}
      :is(#dcBook,#dcAttached,#dcActions button,#dcNotice button,#dcDialog button:where(:not(.ovl-x))) {display:inline-flex;justify-content:center;align-items:center;gap:7px;min-height:40px;border:none;background:none;padding:0;cursor:pointer;color:var(--bl-acc,var(--green-dark));font:500 13px Geologica,sans-serif}
      button#dcBook {position:absolute;top:50%;transform:translateY(-50%);right:0;width:44px;height:44px;border-radius:50%;background:radial-gradient(circle,var(--bl-tint,var(--green-bg)) 53%,transparent 55%)}
      #dcBook svg {width:19px;height:19px}
      #dcAttached {align-self:flex-end;justify-self:end;min-height:36px;font-size:12px}
      #dcAttached[hidden] {display:none}
      #dcActions,.dc-between,.dc-minor,#dcDialog header {display:flex;justify-content:space-between;align-items:center;gap:8px}
      #dcActions {flex-wrap:wrap;margin-top:12px}
      #dcDialog {position:fixed;inset:0;margin:auto;width:min(488px,94%);max-height:90dvh;padding:17px 20px 20px;overflow:auto;overscroll-behavior:contain;border:1px solid var(--bl-rule2,var(--green-pale));border-radius:16px;background:var(--bl-sheet,var(--card-bg));color:var(--bl-ink,var(--black));font:400 14px/1.45 Geologica,sans-serif;overflow-wrap:anywhere}
      #dcDialog:focus {outline:none}
      #dcDialog::backdrop {background:rgba(0,0,0,.48)}
      #dcDialog h2 {font:600 16px Unbounded,sans-serif;margin:0;color:inherit}
      #dcDialog .ovl-x {border:1px solid var(--bl-rule,var(--border));color:var(--bl-ink2,var(--gray));background:none;box-shadow:none}
      #dcDialog .ovl-x svg {color:inherit}
      #dcDialog .ovl-x:focus-visible {outline-offset:2px;border-radius:8px}
      #dcDialog svg {flex:none}
      #dcDialog :is(p,small,label,svg),#dcNotice,#dcError,.dc-minor {color:var(--bl-ink2,var(--gray));font-size:12px}
      #dcDialog p,#dcNotice:not(:empty),#dcError:not(:empty) {margin-top:10px}
      #dcDialog label {display:block;margin-top:14px}
      #dcDialog input {width:100%;min-width:0;min-height:44px;font:400 16px Geologica,sans-serif;color:var(--bl-ink,var(--black));background:transparent;border:none;border-bottom:1px solid var(--bl-rule2,var(--green-pale))}
      #dcDialog .dc-search {display:flex;align-items:center;gap:10px;border-bottom:1px solid var(--bl-rule2,var(--green-pale))}
      /* Как в поиске печей (.cso-search), линия принадлежит всей строке. */
      #dcDialog .dc-search:focus-within {border-bottom-color:var(--bl-acc2,var(--green-mid))}
      #dcDialog #dcSearch {appearance:none;border:0;border-radius:0;outline:none;box-shadow:none}
      #dcDialog input::placeholder {font-size:14px}
      .dc-minor {margin:20px 0 4px}
      #dcDialog :is(.dc-person,.dc-related),#dcDialog .dc-line,.dc-identity {display:flex;justify-content:flex-start;text-align:left;align-items:center;gap:12px;padding:12px 0;width:100%;border-bottom:1px solid var(--bl-rule,var(--green-bg));font-size:14px}
      #dcDialog .dc-person,.dc-related span {color:var(--bl-ink,var(--black))}
      #dcDialog .dc-related {justify-content:space-between}
      #dcDialog .dc-related b {font-weight:500;flex:none;white-space:nowrap}
      #dcDialog small {display:block;font-weight:400;margin-top:3px}
      #dcDialog strong {font-size:15px;font-weight:600}
      #dcDialog .dc-identity strong {font-size:17px}
      .dc-identity {border:0}
      .dc-avatar,.dc-count,#dcActions #dcStore:disabled,#dcBook:hover {color:var(--bl-acc,var(--green-dark));background:var(--bl-tint,var(--green-bg))}
      .dc-avatar {display:grid;place-items:center;width:40px;height:40px;border-radius:50%;flex:none;font-weight:600}
      .dc-identity .dc-avatar {width:50px;height:50px;font-size:16px}
      .dc-count {margin-left:auto;border-radius:15px;padding:3px 9px;font-size:12px}
      #dcDialog .dc-primary,#dcActions #dcStore {background:var(--bl-fill,var(--green-mid));color:var(--bl-on-acc,#fff);border-radius:9px;padding:7px 11px}
      #dcDialog .dc-primary {width:100%;margin-top:18px;min-height:44px}
      #dcDialog .dc-primary svg {color:inherit}
      #dcDialog :focus-visible,#dcBook:focus-visible,#dcAttached:focus-visible,#dcActions button:focus-visible {outline:2px solid var(--bl-acc,var(--green-dark));outline-offset:2px}
      #dcDialog:has(#dcForm) {width:min(720px,94%);overflow:hidden;box-sizing:border-box}
      #dcDialog:has(#dcForm)[open],#dcDialog #dcForm {display:flex;flex-direction:column;min-height:0}
      #dcDialog:has(#dcForm) header {border-bottom:2px solid var(--bl-acc,var(--green-mid));padding-bottom:14px;flex:none}
      #dcDialog .dc-tools {display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:4px 10px;padding:8px 0;border-bottom:1px solid var(--dp-rule,var(--border));flex:none}
      #dcDialog #dcScan {min-height:28px;border:1px solid var(--bl-acc,var(--green-mid));padding:5px 9px;color:inherit;font-size:12px}
      #dcDialog #dcScan svg {color:inherit}
      #dcDialog #dcFile {display:none}
      #dcForm footer {flex:none;display:flex;align-items:center;flex-wrap:wrap;gap:10px 16px;padding-top:12px;border-top:1px solid var(--bl-rule,var(--border))}
      #dcForm #dcError:empty {display:none}
      #dcForm #dcError {flex-basis:100%;margin:0}
      #dcDialog #dcForm footer p {flex:1 1 18rem;margin:0}
      #dcDialog #dcForm .dc-primary {width:fit-content;max-width:100%;padding-inline:18px;margin:0 0 0 auto}
      #dcDialog .dc-fields {overflow:auto;padding:0 4px 14px;margin:0 -4px;scroll-padding-block:10px}
      #dcDialog .dc-fields label {display:flex;flex-direction:column;justify-content:space-between;min-width:0;gap:4px}
      #dcDialog .dc-fields :is(input,textarea) {box-sizing:border-box;width:100%;max-width:100%;min-width:0;padding:5px 2px;border-radius:0}
      body.dark #dcDialog input[type=date] {color-scheme:dark}
      #dcDialog .dc-fields textarea {font:400 16px/1.3 Geologica,sans-serif;resize:vertical;background:transparent;color:var(--bl-ink,var(--black));border:none;border-bottom:1px solid var(--bl-rule2,var(--green-pale))}
      #dcDialog :is(.dc-pair,.dc-dates,.dc-issuer) {display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:12px}
      #dcDialog .dc-dates {grid-template-columns:repeat(auto-fit,minmax(min(150px,100%),1fr))}
      #dcDialog .dc-issuer {grid-template-columns:minmax(0,2fr) minmax(110px,1fr)}
      #dcDialog #dcForm button:disabled,#dcDialog #dcScan:disabled {opacity:.6;cursor:progress}
      @media(max-width:370px) {
        #dcDialog :is(.dc-pair,.dc-issuer) {grid-template-columns:1fr}
        #dcDialog #dcScan,#dcDialog #dcBack {font-size:11px;gap:3px}
      }
      @media(max-height:520px) {
        #dcDialog:has(#dcForm)[open] {display:block;overflow:auto}
        #dcDialog .dc-fields {overflow:visible}
      }
      @media (max-width:480px) {
        #dcDialog {padding:13px 14px 16px}
        #dcDialog h2,#dcDialog strong {font-size:14px}
        #dcDialog .dc-person {gap:9px}
        #dcActions #dcStore,#dcActions #dcUse {font-size:12px;padding:5px 7px}
      }
    `;
    document.head.append(style);
    dialog = document.createElement('dialog');
    dialog.id = 'dcDialog';
    dialog.setAttribute('aria-labelledby', 'dcTitle');
    document.body.append(dialog);
    dialog.addEventListener('keydown', e => { if (e.key === 'Escape') e.stopPropagation(); });
    dialog.addEventListener('close', () => { if (!dialog.open) dialog.replaceChildren(); });
    const wrap = document.createElement('div');
    wrap.className = 'dc-wrap';
    input.before(wrap);
    wrap.append(input);
    input.insertAdjacentHTML('afterend', `<button type="button" id="dcBook" aria-label="Контакты" title="Контакты" aria-haspopup="dialog">${icon('book')}</button>`);
    wrap.insertAdjacentHTML('afterend', `<button type="button" id="dcAttached" hidden aria-haspopup="dialog">${icon('check')}Контакт привязан${icon('next')}</button>`);
    el('cdPassportCode').parentElement.parentElement.insertAdjacentHTML('afterend', `
      <div class="field"><label for="dcClient">ФИО заказчика</label><input id="dcClient" type="text" placeholder="Фамилия Имя Отчество"></div>
      <div id="dcActions"><button type="button" id="dcStore"></button><button type="button" id="dcUse" aria-haspopup="dialog">Выбрать контакт</button></div>
      <div id="dcNotice" role="status"></div>`);
    input.addEventListener('input', sync);
    el('dcClient').oninput = e => {
      if (!editable()) { sync(); return; }
      безЦифр(e.target);
      input.value = e.target.value;
      input.dispatchEvent(new Event('input', {bubbles:true}));
      пометитьПресетГрязным();
    };
    function open(contract, linked = false) {
      sync();
      fromContract = contract;
      query = '';
      guard(() => {
        const current = linked && read().find(c => c.id === link);
        if (current) profile(current);
        else directory();
      })();
    }
    el('dcBook').onclick = () => open(false);
    el('dcAttached').onclick = () => open(false, true);
    el('dcUse').onclick = () => open(true);
    el('dcStore').onclick = () => {
      if(!editable())return;
      sync();
      fromContract = true;
      query = '';
      const note = el('dcNotice');
      guard(() => save(customer(), link, note, person => {
        restore(person.id);
        saved = customer();
        sync();
        onContractDataInput();
        note.textContent = 'В контакте сохранены только данные заказчика. Участок и договор остались в пресете.';
      }))();
    };
    restore(link);
  }
  window.DesignContacts = {init, snapshot, restore, sync};
})();
