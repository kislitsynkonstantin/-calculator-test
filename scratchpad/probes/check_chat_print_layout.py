"""PDF из чата. BM_LIBS как в check_approval_report.py, либо путь к node_modules.
Проверка на учебных документах, без сети. Нужны Chromium, Playwright и PyMuPDF.
"""
import base64
import os
from pathlib import Path

import fitz
from playwright.sync_api import sync_playwright

import check_shared_lock_btn as fixture


def library(npm, unpacked):
    root = Path(os.environ['BM_LIBS'])
    return root / npm if (root / npm).exists() else root / unpacked


def check(browser, url, width):
    phone = width < 500
    p = browser.new_page(viewport={'width': width, 'height': 844}, is_mobile=phone,
                         has_touch=phone, service_workers='block')
    p.route('**/*', lambda r: r.continue_() if r.request.url.startswith(url) else r.abort())
    p.route('**/jspdf.umd.min.js', lambda r: r.fulfill(path=library(
        'jspdf/dist/jspdf.umd.min.js', 'jspdf/package/dist/jspdf.umd.min.js')))
    p.route('**/html2canvas.min.js', lambda r: r.fulfill(path=library(
        'html2canvas/dist/html2canvas.min.js', 'h2c/package/dist/html2canvas.min.js')))
    p.add_init_script(fixture.ЗАГЛУШКА + chr(10) + fixture.ТАБЛИЦЫ_JS)
    p.goto(url + 'index.html')
    p.wait_for_function('window._sbProfile && !!_sbUser')
    p.evaluate("""async () => {
      await loadSbProfile();
      selectProjectOption(0);
      await new Promise(r=>setTimeout(r,800));
      getCustomOpts('interior').push({id:customIdCounter++,name:'Отделка',price:50000,checked:true});
      document.getElementById('cashDiscountCheck').checked=true;
      calc();
      openPrintPreview();
      _activeSharedCode='314159';
      const picture=(w,h)=>{
        const c=document.createElement('canvas');
        c.width=w; c.height=h;
        const ctx=c.getContext('2d');
        ctx.fillStyle='#ee0011'; ctx.fillRect(0,0,w,h);
        return c.toDataURL();
      };
      разложитьСнимки=async()=>({виз:[picture(1200,600)],план:[picture(600,900)]});
      window.layout=[];
      const load=подключитьСкрипт;
      подключитьСкрипт=async (...args)=>{
        const result=await load(...args);
        if(args[0]===H2C_АДРЕС){
          const doc=args[2];
          const capture=doc.defaultView.html2canvas;
          doc.defaultView.html2canvas=(body,options)=>{
            const bars=body.querySelector('.bars');
            if(bars){
              const {top,bottom}=bars.getBoundingClientRect();
              const cut=options.y+options.height;
              if(top+1<cut && cut<bottom-1) throw Error('Разрыв шкалы гарантий');
            }
            return capture(body,options);
          };
          for(const selector of ['.g1','.v1-two']) {
            const el=doc.querySelector(selector);
            if(el) layout.push(doc.defaultView.getComputedStyle(el).gridTemplateColumns.split(' ').length);
          }
        }
        return result;
      };
    }""")
    counts = {}
    for key in ['appx', 'contract-1', 'contract-2', 'cash', 'spec-1', 'spec-2', 'rules', 'consent']:
        data, columns, cuts = p.evaluate("""async key=>{
          layout=[];
          const pdf=await pdfДокумента(сПалитрой(await htmlДокументаКомплекта(key)));
          const data=await new Promise(resolve=>{
            const r=new FileReader();
            r.onload=()=>resolve(r.result.split(',')[1]);
            r.readAsDataURL(pdf);
          });
          return [data,layout,pdf.вслепую];
        }""", key)
        assert not cuts, (key, cuts)
        if key.startswith('contract'):
            assert columns == [3, 2], (key, columns)
        with fitz.open(stream=base64.b64decode(data), filetype='pdf') as doc:
            counts[key] = len(doc)
            for i, page in enumerate(doc):
                assert abs(page.rect.width-595) < 1 and abs(page.rect.height-842) < 1
                pix = page.get_pixmap()
                pixels = pix.samples
                assert sum(x < 190 for x in pixels) > 500, (key, i, 'Пустая страница')
                if key == 'appx':
                    red = [n//3 for n in range(0, len(pixels), 3)
                           if pixels[n]>180 and pixels[n+1]<40 and pixels[n+2]<70]
                    xs = [x % pix.width for x in red]
                    ratio = (max(xs)-min(xs)) / (red[-1]//pix.width-red[0]//pix.width)
                    assert abs(ratio-[2, 2/3][i]) < .03, (width, i, ratio)
            print(width, key, len(doc), columns, flush=True)
    assert counts['appx'] == 2 and counts['cash'] == counts['consent'] == 1
    p.close()
    return counts


if __name__ == '__main__':
    server, port = fixture.сервер()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=fixture.хром())
            url = f'http://127.0.0.1:{port}/'
            mobile = check(browser, url, 390)
            desktop = check(browser, url, 1440)
            assert mobile == desktop, (mobile, desktop)
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
