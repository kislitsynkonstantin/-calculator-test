"""Offline PDF batch export. Use BM_LIBS as in check_chat_print_layout.py."""
import os
from pathlib import Path

import fitz
from playwright.sync_api import sync_playwright, expect

import check_shared_lock_btn as fixture
import check_eng_contract as eng
from check_capture_fonts import load_fonts, verify_fonts
from check_chat_print_layout import library


def check_spec_flyout(page):
    fly = page.locator('#specFlyout')
    assert page.evaluate("документыКомплекта().map(x=>x.к).filter(k=>k.startsWith('contract-'))") == [
        'contract-1', 'contract-2', 'contract-eng']
    page.locator('#previewEntityBtn').click()
    page.locator('#contractChevron').click()
    expect(fly.locator('button')).to_have_count(3)
    fly.get_by_text('Договор на отделку', exact=True).click()
    page.locator('#previewEntityBtn').click()
    page.locator('#previewEntityMenu [data-entity="payment"]').click()
    page.locator('#previewEntityBtn').click()
    expect(page.locator('#contractSelection')).to_have_text('Договор на отделку')
    page.locator('#contractSelection').click()
    expect(fly).to_be_hidden()
    assert page.evaluate("previewEntity==='contract' && договорОкна()===2")
    for contract in (7, 7, 1, 2, None):
        page.locator('#previewEntityBtn').click()
        page.locator('#specChevron').click()
        expect(fly).to_be_visible()
        expect(page.locator('#specSelection')).to_have_text(fly.locator('[aria-current=true]').inner_text())
        box = fly.bounding_box()
        assert box['x'] + box['width'] <= page.viewport_size['width']
        name = page.evaluate('id=>id ? contractsConfig.find(c=>c.id===id).name : "Все разделы"', contract)
        fly.get_by_text(name, exact=True).click()
        expect(fly).to_be_hidden()
        expect(page.locator('#specSelection')).to_have_text(name)
        page.locator('#previewEntityBtn').click()
        page.locator('#previewEntityMenu [data-entity="payment"]').click()
        page.locator('#previewEntityBtn').click()
        page.locator('#previewEntityMenu [data-entity="spec"]').click()
        expect(fly).to_be_hidden()
        expect(page.locator('#previewEntityMenu')).to_be_hidden()
        assert page.evaluate("""id=>{
            const c=contractsConfig.find(c=>c.id===id);
            const keys=(c ? разделыДляДоговора(c) : SECTIONS.map(s=>s.key)).filter(k=>!isPrintSectionEmpty(k));
            return previewEntity==='spec' && printActiveContractId===id &&
              keys.length===printActiveSections.size && keys.every(k=>printActiveSections.has(k));
        }""", contract)


def check_payment(page, cash_discount):
    """Export the opposite of the discount-based default to catch stale batch choices."""
    default = 'cash' if cash_discount else 'invoice'
    selected = 'invoice' if cash_discount else 'cash'
    page.locator('#previewEntityBtn').click()
    menu = page.locator('#previewEntityMenu')
    entry = menu.locator('[data-entity="payment"]')
    expect(entry).to_have_count(1)
    title = entry.locator('.ent-name > span')
    expect(title).to_have_text('Оплата')
    label = entry.locator('#paymentSelection')
    labels = {'cash': 'Приходник', 'invoice': 'Счёт'}
    assert label.bounding_box()['y'] >= title.bounding_box()['y'] + title.bounding_box()['height']
    expect(label).to_have_text(labels[default] + ' · Основной')
    expect(menu.locator('[data-entity="invoice"],[data-entity="cash"]')).to_have_count(0)
    entry.click()
    panel = page.locator('#invoicePanel')
    contract = panel.locator('#invoiceContract')
    expect(panel.locator('[data-payment-mode]')).to_have_count(2)

    def check_mode(kind, name):
        expect(label).to_have_text(labels[kind] + ' · ' + name)
        expect(panel.locator('[data-payment-mode][aria-pressed="true"]')).to_have_attribute(
            'data-payment-mode', kind)
        expect(contract).to_be_visible()
        # Все шесть полей начинаются на одной вертикали даже при двухстрочной подписи.
        left = panel.locator('.ко-ряд > .ко-м + *').evaluate_all(
            'fields => fields.map(el => el.getBoundingClientRect().left)')
        assert len(left) == 6 and max(left) - min(left) < 1, (kind, left)
        note = panel.locator('.payment-note')
        if cash_discount and kind == 'invoice':
            expect(note).to_be_visible()
            expect(note).to_contain_text('За наличные')
            assert 'За наличные' not in page.evaluate('invoiceHtml()')
        else:
            expect(note).to_have_count(0)
        assert page.locator('#cashDiscountCheck').is_checked() == cash_discount
        for command in ('cash', 'invoice'):
            assert page.evaluate("""k=>доступнаКомандаПресета(командыПресета.find(x=>x[2]===k))""",
                                 command) == (command == kind)
        assert page.evaluate("""()=>документыКомплекта().filter(x=>['invoice','cash'].includes(x.к))
            .map(x=>x.к)""") == [kind]
        assert page.evaluate("""k=>документыКомплекта({закрыт:true}).some(x=>x.к===k && !x.можно)""",kind)

    def toggle_stage(n):
        stage = panel.locator(f'[data-ko-p="{n}"]')
        if not stage.is_visible():
            panel.locator('.ко-кнопка').click()
        stage.click()
        if stage.is_visible():
            panel.locator('.ко-кнопка').click()

    check_mode(default, 'Основной')
    accountant = panel.locator('#paymentAccountant')
    expect(accountant).to_have_value('Баранов Г.Н.')
    page.evaluate("appSettings.signatoryName='Петров Н.И.'")
    accountant.fill('Соколова Е.А.')
    accountant.blur()
    page.evaluate('() => settingsWrite')
    assert page.evaluate("""() => window.__ТАБЛИЦЫ.profiles.find(p=>p.id===_sbUser.id)
        .app_settings.paymentAccountant.name""") == 'Соколова Е.А.'
    expect(contract.locator('option[value="7"]')).to_contain_text('Инженерка')
    assert {'1','2','7'} <= set(contract.locator('option').evaluate_all('xs=>xs.map(x=>x.value)'))
    contract.select_option('2')
    expect(label).to_have_text(labels[default] + ' · Отделка')
    contract.select_option('7')
    total = panel.locator('.ко-итог b')
    expect(total).to_have_text('86 419 ₽')
    toggle_stage(1)
    expect(page.locator('#printDocBtn')).to_be_disabled()
    toggle_stage(1)
    toggle_stage(2)
    expect(total).to_have_text('123 456 ₽')
    for kind in (default, selected):
        if kind != default:
            panel.locator(f'[data-payment-mode="{kind}"]').click()
        check_mode(kind, 'Инженерка')
        expect(accountant).to_have_value('Соколова Е.А.')
        assert page.evaluate("htmlОткрытогоДокумента()").count('Соколова Е.А.') == (2 if kind == 'cash' else 1)
        expect(contract).to_have_value('7')
        expect(total).to_have_text('123 456 ₽')
        expect(page.locator('#printDocBtn')).to_be_enabled()
        order = page.evaluate("collectState().cashOrder")
        assert order['договор'] == 7 and sorted(order['отмечены']['7']) == [1, 2], order
        if kind == 'invoice':
            assert page.evaluate('''() => {
                const doc=new DOMParser().parseFromString(invoiceHtml(),'text/html');
                return Array.from(doc.querySelectorAll('.inv-signer b'), el=>el.textContent);
            }''') == ['Петров Н.И.', 'Соколова Е.А.']
            panel.locator('#invoiceDate').fill('2026-09-21')
            panel.locator('#invoiceNumber').fill('55')
            panel.locator('#invoiceNumber').blur()
            assert page.evaluate("""()=>{
              const m=invoiceModel();
              return m.total===123456 && m.number==='55' && m.date==='2026-09-21' &&
                m.rows.length===2 && invoiceHtml().includes('5 878,86');
            }""")
        else:
            expect(panel.locator('#koNum')).to_be_visible()
            expect(panel.locator('#koDate')).to_be_visible()

    page.evaluate("setPreviewEntity('spec')")
    assert page.evaluate("""()=>документыКомплекта().filter(x=>['cash','invoice'].includes(x.к) &&
        x.можно).map(x=>x.к)""") == [selected]
    return selected


def check(browser, url, width):
    page = browser.new_page(viewport=dict(width=width, height=844), device_scale_factor=2,
                            has_touch=width<500, is_mobile=width<500, service_workers='block')
    page.route('**/*', lambda r: r.continue_() if r.request.url.startswith(url) else r.abort())
    load_fonts(page)
    page.route('**/jspdf.umd.min.js', lambda r: r.fulfill(path=library(
        'jspdf/dist/jspdf.umd.min.js', 'jspdf/package/dist/jspdf.umd.min.js')))
    page.route('**/html2canvas.min.js', lambda r: r.fulfill(path=library(
        'html2canvas/dist/html2canvas.min.js', 'h2c/package/dist/html2canvas.min.js')))
    page.add_init_script(fixture.ЗАГЛУШКА + chr(10) + fixture.ТАБЛИЦЫ_JS +
                         ";window.__ТАБЛИЦЫ.profiles[0].role='admin';")
    downloads = []
    page.on('download', lambda d: downloads.append(d))
    page.on('pageerror',lambda e: print(str(e)[:180]))
    page.goto(url+'index.html')
    page.wait_for_function('window._sbProfile && !!_sbUser')
    page.evaluate(eng.SEED.replace('Договор 3','Инженерка'))
    page.evaluate("""cash=>{
      document.getElementById('cashDiscountCheck').checked=cash;
      calc();
      openPrintPreview();
      _activeSharedCode='314159';
      const pic=document.createElement('canvas');
      pic.getContext('2d').fillRect(0,0,100,100);
      разложитьСнимки=async()=>({виз:[pic.toDataURL()],план:[]});
    }""", width<500)
    page.evaluate("dark => document.body.classList.toggle('dark',dark)", width<500)
    page.wait_for_timeout(3600)
    page.evaluate("""()=>{
      window.printJobs=[];
      напечататьВКадре=(html,title)=>printJobs.push({html,title});
      Object.defineProperty(navigator,'canShare',{value:({files})=>files.length>0});
      Object.defineProperty(navigator,'share',{value:async({files})=>window.shared=files.map(f=>f.name)});
    }""")
    check_spec_flyout(page)
    selected = check_payment(page, cash_discount=width<500)
    menu=page.locator('#printAllMenu')
    go=menu.locator('.pa-go')
    split=menu.locator('.pa-split')
    page.locator('#printAllBtn').click()
    expect(menu.locator('.pa-mode')).to_have_count(0)
    expect(go).to_have_text('Скачать одним PDF')
    expect(split).to_have_text('Скачать отдельными PDF 10')
    expect(split).to_be_enabled()
    # Проверка комплекта не должна отправлять файлы после отмены.
    expect(menu.locator('.kit-check')).to_contain_text('Не указаны ФИО')
    for button in (go,split):
        page.once('dialog',lambda d: d.dismiss())
        button.click()
        expect(menu).to_be_visible()
        assert not downloads and page.evaluate('!printJobs.length && !сборкаPDF')
    page.on('dialog',lambda d: d.accept() if d.type=='confirm' else d.dismiss())
    go.click()
    page.wait_for_function('printJobs.length===1')
    assert page.evaluate("printJobs[0].title.startsWith('Комплект_') && printJobs[0].html.includes('71452')")
    assert page.evaluate("printJobs[0].html.includes('inv-paper')")== (selected=='invoice')
    assert not downloads
    page.locator('#printAllBtn').click()
    menu.locator('.pa-all').click()
    expect(menu.locator('.kit-check')).to_be_hidden()
    expect(go).to_be_disabled()
    expect(split).to_be_disabled()
    expect(split.locator('b')).to_have_text('0')
    menu.locator('.pa-all').click()
    expect(go).to_be_enabled()
    expect(split).to_be_enabled()
    expect(split.locator('b')).to_have_text('10')
    page.mouse.move(0,0)
    page.wait_for_timeout(300)
    print(width,verify_fonts(page,menu),menu.bounding_box())
    assert menu.evaluate("""m=>{
        const button=document.getElementById('printAllBtn').getBoundingClientRect();
        const menu=m.getBoundingClientRect();
        if(Math.abs(menu.left-Math.max(12,button.right-menu.width))>1 || menu.top<button.bottom) return false;
        const [one,many]=m.querySelectorAll('.pa-f button');
        const a=one.getBoundingClientRect(), b=many.getBoundingClientRect();
        return m.scrollWidth<=m.clientWidth+1 && m.getBoundingClientRect().right<=innerWidth &&
          a.height>=44 && b.height>=47 && a.bottom<b.top && b.bottom<=innerHeight &&
          [one,many].every(el=>el.scrollWidth<=el.clientWidth+1)
    }""")
    page.screenshot(path=Path(os.getenv('BM_SHOTS','/tmp'))/f'split-{width}.png')
    if width>500:
        menu.locator('.pa-i',has_text='Согласие').click()
        expect(split.locator('b')).to_have_text('9')
    split.click()
    page.wait_for_function('!сборкаPDF', timeout=170000)
    page.wait_for_timeout(600)
    print(page.locator('#pdfBatch').inner_text()[:650],len(downloads))
    assert len(downloads)==(10 if width<500 else 9)
    assert len({d.suggested_filename for d in downloads})==len(downloads)
    for kind, name in [('invoice','Счёт_на_оплату'), ('cash','Приходный_ордер')]:
        assert sum(name in d.suggested_filename for d in downloads) == int(kind == selected)
    for i,d in enumerate(downloads,1):
        assert d.suggested_filename.startswith(f'{i:02d}_')
        with fitz.open(stream=d.path().read_bytes(),filetype='pdf') as doc:
            assert len(doc) and all(abs(x.rect.width-595)<2 for x in doc)
    page.locator('#pdfBatch button:first-child').click()
    assert page.evaluate('window.shared')==[d.suggested_filename for d in downloads]
    page.locator('#pdfBatch button:last-child').click()
    page.locator('#printAllBtn').click()
    expect(go).to_have_text('Скачать одним PDF')
    expect(split.locator('b')).to_have_text(str(len(downloads)))
    assert page.evaluate('printJobs.length')==1
    page.close()


if __name__=='__main__':
    server,port=fixture.сервер()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.environ['BM_CHROMIUM'])
            for w in [390,1440]:
                check(browser,f'http://127.0.0.1:{port}/',w)
            browser.close()
    finally:
        server.shutdown()
