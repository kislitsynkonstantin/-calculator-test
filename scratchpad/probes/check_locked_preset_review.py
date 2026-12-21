"""Стрелка в чат, общие пропуски, актуальность согласования и имена ручных опций."""
from check_locked_details import SETUP, сервер, хром, ЗАГЛУШКА, ТАБЛИЦЫ_JS, sync_playwright

CHECK = """async () => {
  const test = (ok, message) => { if (!ok) throw Error(message); };
  const row = window.__ТАБЛИЦЫ.preset_links[0], sp = _sharedPresets[0];
  row.locked = sp.locked = true;
  const code = sp.short_code;
  const sec = SECTIONS[0].key;
  const own = { id: 1018, name: 'Подготовить перголу', price: 12345, checked: true };
  getCustomOpts(sec).push(own);
  const item = buildCustomOptItem(sec, own);
  document.getElementById('optionSections').append(item);
  const checkbox = document.getElementById('chk_custom_1018');
  item.querySelector('.opt-chat-btn').click();
  test(_пкВкладка === 'm' && _чатЧерновик.опции.some(о => о.k === 'custom_1018'), 'Стрелка под замком не открыла чат');
  item.querySelector('.opt-gift-btn').click();
  test(!giftedOpts.has('custom_1018') && checkbox.checked, 'Чат изменил расчёт или замок не удержал подарок');
  row.locked = sp.locked = false;
  item.querySelector('.opt-gift-btn').click();
  await new Promise(resolve => setTimeout(resolve, 100));
  const event = (window.__ТАБЛИЦЫ.events || []).find(с => с.event_type === 'gift_marked');
  test(event?.details.obj === own.name, 'В журнал попал идентификатор вместо названия');
  test(event.details.rows.some(р => р.k === 'Цена в итоге'), 'Не записана цена ручной опции');
  test(подробностьЖурналаПресета(event, '').includes(own.name), 'Мини-окно не показало имя');
  const legacy = { ...event, details:{ presetCode:code, obj:'custom_1018' } };
  test(подробностьЖурналаПресета(legacy, '').includes(own.name), 'Старая запись: имя не найдено');
  sp.locked = row.locked = true;

  let writes = 0;
  window.__RPC.set_preset_check_skip = ({p_code, p_key, p_skip}) => {
    test(p_code === code && row.locked, 'Пропуск ушёл мимо закрытого пресета');
    writes++;
    const keys = new Set(row.check_skipped || ['в||Старый пропуск']);
    if (p_skip) keys.add(p_key); else keys.delete(p_key);
    row.check_skipped = [...keys];
    return row.check_skipped;
  };
  const a = ключПроверки('з', 'Уточнить окраску', sec), b = ключПроверки('в', 'Проверить планировку');
  const total = row.spec_state.totalNum;
  await Promise.all([переключитьПропускПроверки(a), переключитьПропускПроверки(b)]);
  test(writes === 2 && row.check_skipped.includes(a) && row.check_skipped.includes(b), 'Пропуски не записались для редактора');
  _sbProfile.role = 'admin';
  await переключитьПропускПроверки(a);
  test(writes === 3 && !row.check_skipped.includes(a) && row.check_skipped.includes(b), 'Администратор не вернул пункт');
  test(row.spec_state.totalNum === total && !row.spec_state.checkSkipped.includes(b), 'Изменились данные спецификации');
  _sbProfile.role = 'manager';
  await переключитьПропускПроверки(a);
  test(writes === 3, 'Менеджер изменил общую проверку');
  _sbProfile.role = 'admin';
  collabApplyIncoming({...row,check_skipped:[a,b]}, row);
  test(пропускиПроверки().has(a) && пропускиПроверки().has(b), 'Пропуск коллеги не дошёл');
  sp.check_skipped = [...row.check_skipped];
  openSharedPreset(code);
  await new Promise(resolve => setTimeout(resolve, 800));
  test(пропускиПроверки().has(b) && !пропускиПроверки().has(a), 'Повторное открытие потеряло общие пропуски');

  const pr = {замечания:[], вопросы:[]};
  const stamp = отпечатокСостава(составДляСогласования());
  test(stamp, 'Расчёт не загружен');
  _согласование = {код:code, строка:{ code, state:'pending', sent_print:stamp, price_print:stamp, price_by:'editor' }};
  _чат.код = code;
  _чат.сообщения = [];
  const button = () => new DOMParser().parseFromString(блокСогласованияHtml(pr),'text/html').querySelector('[data-act="ap-ok"]');
  test(button() && !button().disabled && button().textContent === 'Согласовать чек-лист', 'Не видно доступного согласования чек-листа');
  _чат.сообщения=[{kind:'msg', id:'repair', review_state:'open'}];
  test(button()?.disabled, 'Можно согласовать с открытой правкой чата');
  _чат.сообщения=[];
  _согласование.строка.sent_print='previous';
  test(button()?.disabled, 'Можно согласовать изменившийся расчёт без повторной отправки');
  _согласование.строка.signed_at=new Date().toISOString();
  await переключитьПропускПроверки(a);
  test(writes === 3, 'Пропуск записался после подписания');
}"""
if __name__ == '__main__':
    server, port = сервер()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=хром(), args=['--no-sandbox'])
            url = f'http://127.0.0.1:{port}/'
            for width in (390, 1440):
                page = browser.new_page(viewport={'width': width, 'height': 900}, has_touch=width == 390)
                page.route('**/*', lambda r: r.continue_() if r.request.url.startswith(url) else r.abort())
                page.add_init_script(ЗАГЛУШКА + '\n' + ТАБЛИЦЫ_JS)
                page.goto(url)
                page.wait_for_function('window._sbProfile && !!_sbUser')
                page.evaluate("() => selectProjectOption(0)")
                page.wait_for_timeout(400)
                page.evaluate(SETUP, False)
                page.evaluate("() => { _sbProfile.role = 'editor'; }")
                page.wait_for_timeout(1800)
                page.evaluate(CHECK)
                print(width, 'OK', flush=True)
                page.close()
    finally:
        server.shutdown()
