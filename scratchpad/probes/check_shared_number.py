"""Ввод номера между ответом замка и запоздалым уведомлением Supabase."""
from check_shared_lock_btn import ЗАГЛУШКА, ТАБЛИЦЫ_JS, сервер, хром
from playwright.sync_api import sync_playwright

def проверить(page, автор):
    page.evaluate("""own => {
      const state = collectState();
      state.contractNumber = '';
      const author = own ? _sbUser.id : 'other';
      const row = {short_code:'314159', author_id:author, author_name:'Автор',
        is_public:true, name:'Проба', locked:true, last_edited_by:author,
        state,...splitStateToGranular(state)};
      window.__ТАБЛИЦЫ.preset_links = [structuredClone(row)];
      _sharedPresets = [row];
      window.__RPC.set_preset_lock = ({p_locked}) => {
        window.__ТАБЛИЦЫ.preset_links[0].locked = p_locked;
        return true;
      };
      openSharedPreset(row.short_code);
    }""", автор)
    page.wait_for_timeout(550)
    page.evaluate("togglePresetLock('314159',true)")
    field = page.locator('#contractNumber')
    field.fill('12345678', force=True)
    assert field.input_value() == '12345678'
    page.evaluate("""() => {
      const {short_code, locked, author_id, last_edited_by, requisites, is_public} =
        structuredClone(window.__ТАБЛИЦЫ.preset_links[0]);
      приходОбщего({eventType:'UPDATE',old:{short_code},
        new:{short_code, locked, author_id, last_edited_by, requisites, is_public}});
    }""")
    assert field.input_value() == '12345678', ('Сброс после открытия', автор, field.input_value())
    if not автор:
        page.evaluate("""() => {
          const row = structuredClone(window.__ТАБЛИЦЫ.preset_links[0]);
          row.requisites.client = 'Правка коллеги';
          приходОбщего({eventType:'UPDATE',old:{short_code:row.short_code},new:row});
        }""")
        assert page.locator('#clientName').input_value() == 'Правка коллеги'
        assert field.input_value() == '12345678'
    page.wait_for_timeout(2000)
    assert page.evaluate('window.__ТАБЛИЦЫ.preset_links[0].requisites.contractNumber') == '12345678'
    page.evaluate("openSharedPreset('314159')")
    assert field.input_value() == '12345678'
    print('OK', page.viewport_size['width'], 'автор' if автор else 'администратор',flush=True)

if __name__ == '__main__':
    server, port = сервер()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=хром(),args=['--no-sandbox'])
            url = f'http://127.0.0.1:{port}/'
            for width in (390,1440):
                page = browser.new_page(viewport={'width':width,'height':900})
                page.route('**/*',lambda r:r.continue_() if r.request.url.startswith(url) else r.abort())
                page.add_init_script(ЗАГЛУШКА+'\n'+ТАБЛИЦЫ_JS)
                page.goto(url)
                page.wait_for_timeout(1800)
                for own in (True,False):
                    проверить(page,own)
                page.close()
            browser.close()
    finally:
        server.shutdown()
