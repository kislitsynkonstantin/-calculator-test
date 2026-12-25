"""Offline PDF batch export. Use BM_LIBS as in check_chat_print_layout.py."""
import os
from pathlib import Path

import fitz
from playwright.sync_api import sync_playwright, expect

import check_shared_lock_btn as fixture
import check_eng_contract as eng
from check_capture_fonts import load_fonts, verify_fonts
from check_chat_print_layout import library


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
    page.evaluate("""()=>{
      document.getElementById('cashDiscountCheck').checked=true;
      calc();
      openPrintPreview();
      _activeSharedCode='314159';
      const pic=document.createElement('canvas');
      pic.getContext('2d').fillRect(0,0,100,100);
      разложитьСнимки=async()=>({виз:[pic.toDataURL()],план:[]});
    }""")
    page.evaluate("dark => document.body.classList.toggle('dark',dark)", width<500)
    page.wait_for_timeout(3600)
    page.evaluate("""()=>{
      window.printJobs=[];
      напечататьВКадре=(html,title)=>printJobs.push({html,title});
      Object.defineProperty(navigator,'canShare',{value:({files})=>files.length>0});
      Object.defineProperty(navigator,'share',{value:async({files})=>window.shared=files.map(f=>f.name)});
    }""")
    if width>500:
        page.evaluate("""()=>{
          document.getElementById('cashDiscountCheck').checked=false;
          calc();
          обновитьМенюДокумента();
        }""")
        page.locator('#previewEntityBtn').click()
        page.locator('[data-entity="invoice"]').click()
        page.locator('#invoiceContract').select_option('7')
        page.locator('#invoiceNumber').fill('55')
        page.locator('.inv-row input').nth(1).check()
        assert page.evaluate("""()=>{
          const m=invoiceModel();
          return m.total===123456 && m.number==='55' && m.rows.length===2 &&
            collectState().invoice.id===7 && invoiceHtml().includes('5 878,86') &&
            документыКомплекта({закрыт:true}).some(x=>x.к==='invoice' && !x.можно);
        }""")
        page.locator('.inv-select button').click()
        expect(page.locator('#printDocBtn')).to_be_disabled()
        page.locator('.inv-select button').click()
        page.evaluate("setPreviewEntity('spec')")
    for kind in ['invoice','cash']:
        expected=(kind=='invoice')==(width>500)
        assert page.evaluate("""k=>доступнаКомандаПресета(командыПресета.find(x=>x[2]===k)) &&
                              документыКомплекта().some(x=>x.к===k)""",kind)==expected
    menu=page.locator('#printAllMenu')
    go=menu.locator('.pa-go')
    split=menu.locator('.pa-split')
    page.locator('#printAllBtn').click()
    expect(menu.locator('.pa-mode')).to_have_count(0)
    expect(go).to_have_text('Скачать одним PDF')
    expect(split).to_have_text('Скачать отдельными PDF 10')
    expect(split).to_be_enabled()
    go.click()
    page.wait_for_function('printJobs.length===1')
    assert page.evaluate("printJobs[0].title.startsWith('Комплект_') && printJobs[0].html.includes('71452')")
    assert page.evaluate("printJobs[0].html.includes('inv-paper')")== (width>500)
    assert not downloads
    page.locator('#printAllBtn').click()
    menu.locator('.pa-all').click()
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
