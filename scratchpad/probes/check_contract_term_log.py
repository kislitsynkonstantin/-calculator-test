"""Одна правка срока — одно событие. Только локальная заглушка."""
from playwright.sync_api import sync_playwright
import check_shared_lock_btn as c


def check():
    server, port = c.сервер()
    url = f'http://127.0.0.1:{port}/'
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=c.хром())
            page = browser.new_page(service_workers='block')
            page.route('**/*', lambda r: r.continue_() if r.request.url.startswith(url) else r.abort())
            page.add_init_script(c.ЗАГЛУШКА + chr(10) + c.ТАБЛИЦЫ_JS)
            page.goto(url + 'index.html')
            page.wait_for_function('window._sbProfile && !!_sbUser')
            page.evaluate("""async () => {
              await loadSbProfile();
              selectProjectOption(0);
              await new Promise(r => setTimeout(r, 700));
              getCustomOpts('interior').push({id:customIdCounter++,name:'Отделка',price:50000,checked:true});
              calc();
              openPrintPreview();
              выбратьДоговорОкна(2);
              window.terms = [];
              const log = logEvent;
              logEvent = (type, details, opts) => {
                if (type === 'contract_term_changed') terms.push(details.rows[0]);
                return log(type, details, opts);
              };
            }""")
            field = page.locator('#contractTermInput')
            assert field.input_value() == '50'
            for _ in range(25):
                field.press('ArrowUp')
            assert field.input_value() == '75'
            field.press('Tab')
            rows = page.evaluate('terms')
            assert len(rows) == 1, len(rows)
            assert rows[0] == {'k':'Срок · Договор на отделку','a':'50 раб. дн.','b':'75 раб. дн.'}
            field.press('ArrowDown')
            field.press('ArrowUp')
            field.press('Enter')
            assert page.evaluate('terms.length') == 1
            field.fill('80')
            page.evaluate('выбратьДоговорОкна(1)')
            assert page.evaluate('terms[1].b') == '80 раб. дн.'
            assert page.evaluate('terms[1].k') == rows[0]['k']
            field.fill('105')
            field.press('Enter')
            field.press('ArrowUp')
            page.evaluate('closePrintPreview()')
            assert page.evaluate('terms.length') == 4
            assert page.evaluate('terms[3].a') == '105 раб. дн.'
            assert page.evaluate('terms[3].b') == '106 раб. дн.'
            assert page.evaluate('collectState().contractData.termDays[2]') == 80
            browser.close()
    finally:
        server.shutdown()
        server.server_close()


if __name__ == '__main__':
    check()
