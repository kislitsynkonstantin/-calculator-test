"""№ 5. Изолированная сборка PDF и Word на ручных и каталожных позициях.
BM_CHROMIUM=/usr/bin/chromium BM_LIBS=<node_modules> BM_SHOTS=<output> python3 scratchpad/probes/check_tz_columns.py
"""
import base64
import os
import subprocess
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from playwright.sync_api import sync_playwright
import check_preset_chip as chip

ROOT = Path(__file__).resolve().parents[2]
out = Path(os.environ.get("BM_SHOTS", "/tmp"))
libs = Path(os.environ["BM_LIBS"])
cases = [
    ["Раскладка на окнах по проекту", "Раскладка на окнах", "По проекту"],
    ["Деревянное окно из липы с подогревом 1900×600 мм", "Деревянное окно", "Из липы с подогревом 1900×600 мм"],
    ["Дополнительная стеклянная дверь в моечном ПВХ Veka (замена с металлической)", "Дополнительная стеклянная дверь", "В моечном ПВХ Veka (замена с металлической)"],
    ["Входная дверь — стеклянная ПВХ Veka", "Входная дверь", "Стеклянная ПВХ Veka"],
    ["Пластиковые окна Veka softline 70, 5 камер", "Пластиковые окна", "Veka softline 70, 5 камер"],
    ["Энергосберегающие стёкла ClimaGuard (напыление/плёнка)", "Энергосберегающие стёкла", "ClimaGuard (напыление/плёнка)"],
    ["Подоконники: ПВХ-профиль", "Подоконники", "ПВХ-профиль"],
    ["Дверь - ПВХ", "Дверь", "ПВХ"],
    ["Дверь – МДФ", "Дверь", "МДФ"],
    ["Пластиковые подоконники", "Пластиковые подоконники", "Входит"],
    ["Двойной стеклопакет с ламинацией снаружи и внутри (цвет на выбор)", "Двойной стеклопакет", "С ламинацией снаружи и внутри (цвет на выбор)"],
    ["Клеёные столбы на террасе 200×200 мм", "Клеёные столбы", "На террасе 200×200 мм"],
    ["Консультация менеджера по выбору типа фундамента", "Консультация менеджера", "По выбору типа фундамента"],
    ["Выезд инженера по свайному фундаменту", "Выезд инженера", "По свайному фундаменту"],
    ["Пробное бурение для определения несущей способности грунта", "Пробное бурение", "Для определения несущей способности грунта"],
]
def run():
    server, port = chip.сервер()
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(executable_path=chip.хром(), args=['--no-sandbox'])
            p = b.new_page()
            origin = f'http://127.0.0.1:{port}/'
            def route(r):
                url = r.request.url
                if url.endswith('docx.min.js'):
                    vendor = ROOT/'assets/vendor/docx.min.js'
                    js = vendor.read_bytes() if vendor.exists() else subprocess.check_output(
                        ['git', 'show', 'HEAD:assets/vendor/docx.min.js'],cwd=ROOT)
                    r.fulfill(body=js,content_type='application/javascript')
                elif url.endswith('jspdf.umd.min.js'):
                    r.fulfill(path=libs/'jspdf/dist/jspdf.umd.min.js')
                elif url.endswith('html2canvas.min.js'):
                    r.fulfill(path=libs/'html2canvas/dist/html2canvas.min.js')
                elif url.startswith(origin):
                    r.continue_()
                else:
                    r.abort()
            p.route('**/*', route)
            p.add_init_script(chip.ЗАГЛУШКА+'\n'+chip.ТАБЛИЦЫ_JS)
            p.goto(origin+'index.html')
            p.wait_for_function('window._sbProfile && !!_sbUser')
            res=p.evaluate("""async cases=>{
              selectProjectOption(0);
              OPTIONS.splice(0);
              for(const [i,[name]] of cases.entries()){
                const id='tz5_'+i;
                if(i<3) getCustomOpts('windows').push({id,name,checked:true});
                else {OPTIONS.push({id,name,section:i>=12?'foundation':i===11?'frame':'windows',included:i===9});checkedOptions[id]=true;}
              }
              const d=данныеТЗ({code:'123456',preset_name:'Образец'});
              const rows=d.разделы.flatMap(r=>r.строки).map(r=>[r.п,r.з]);
              if(!cases.every(([,a,v])=>rows.some(([x,y])=>a===x&&v===y)))throw Error(JSON.stringify(rows));
              d.разделы=d.разделы.filter(r=>['Фундамент','Конструктив','Окна и двери'].includes(r.имя));
              d.шапка=[{к:'Проект',з:'Пример оформления опций'}];
              d.отделка={общие:[],комнаты:[]};
              const html=htmlТЗ(d),dom=new DOMParser().parseFromString(html,'text/html');
              if([...dom.querySelectorAll('.tz-r')].some(x=>!x.querySelector('.tz-p')||!x.querySelector('.tz-val')))throw Error('PDF columns');
              const encode=blob=>new Promise(resolve=>{const f=new FileReader();f.onload=()=>resolve(f.result.split(',')[1]);f.readAsDataURL(blob)});
              return [await encode(await тзDocx(d)),await encode(await pdfЗаключения(html,'Пример ТЗ · Окна и двери'))];
            }""",cases)
            b.close()
            doc=out/'TZ-5.docx'
            doc.write_bytes(base64.b64decode(res[0]))
            pdf=base64.b64decode(res[1])
            assert pdf.startswith(b'%PDF') and len(pdf)>10000
            (out/'TZ-5.pdf').write_bytes(pdf)
            with ZipFile(doc) as z:
                xml=ET.fromstring(z.read('word/document.xml'))
                rows=[[''.join(c.itertext()) for c in tr.findall('{*}tc')] for tr in xml.iter('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}tr')]
                for _,a,v in cases:
                    assert any(row[1:]==[a,v] for row in rows), (a,v,rows)
            print('OK', len(cases), 'PDF + DOCX')
    finally:
        server.shutdown()

if __name__=='__main__':
    run()
