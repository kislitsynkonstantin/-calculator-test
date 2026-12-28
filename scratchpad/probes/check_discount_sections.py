"""Local Chromium regression for per-contract print checkboxes, with simulated data."""
from pathlib import Path
import os
from playwright.sync_api import sync_playwright
import check_shared_lock_btn as fixture
root=Path(os.getenv('BM_ROOT') or Path(__file__).resolve().parents[2])
entry='https://test.calculator.baniamsk.ru/'
def create(br):
    p=br.new_context(service_workers="block").new_page()
    p.route('**/*',lambda r:r.fulfill(path=root/'index.html') if r.request.url==entry else r.abort())
    load_fonts(p)
    p.add_init_script(fixture.ЗАГЛУШКА+'\n'+fixture.ТАБЛИЦЫ_JS)
    p.on('pageerror',lambda e: print('pageerror',str(e)[:175]))
    p.goto(entry,timeout=110000,wait_until="domcontentloaded")
    p.wait_for_function('!!window._sbProfile&&!!_sbUser&&PROJECTS.length>0',timeout=40000)
    return p
def load(p):
    p.evaluate("""()=>{
    const customOptions={}, amounts={frame:5212657,foundation:300000,interior:2800000,steam:217715,engineering:1490000};
    Object.entries(amounts).forEach(([k,price],i)=>customOptions[k]=[{id:1001+i,name:'Синтетика '+k,checked:true,price}])
    window.__sample={version:1,project:{name:PROJECTS[0][0],data:[...PROJECTS[0]]},tech:'frame',thickness:1,discountPct:2,checkedOptions:Object.fromEntries(OPTIONS.map(o=>[o.id,false])),customOptions,
    contractsConfig:[{id:1,code:'КАР',color:'#136b33',name:'Основной договор',sections:['foundation','frame','insulation','exterior','windows','roof','extra','paint','engineering']},{id:2,code:'ОТД',name:'Отделка',color:'#ccaa22',sections:['interior','steam','stove']}], ppState:{}};
    restoreState(structuredClone(__sample));
    }""")
    p.wait_for_timeout(700)
    print('base',p.evaluate("() => [_secTotalsCache,window._итогДоСкидки,_currentTotal]"))
from check_capture_fonts import load_fonts
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
 p=create(b);load(p)
 e=p.evaluate
 e("""()=>{printSelectContract(1,false);togglePrintSection('engineering',false);cdOpenSettings()}""")
 def verify(base,cut,net,finish,grand):
  nums=e("""()=>{const n=s=>Number(s.textContent.replace(/[^0-9]/g,''));return ['.item .line span','.item .net span','.item .net strong','.item:nth-child(2) .line span','#cdGrand'].map(k=>n(document.querySelector('#cdDialog '+k)))}""")
  print(nums)
  assert nums==[base,cut,net,finish,grand]
 verify(5512657,110253,5402404,3017715,8359765)
 p.locator('#cdDialog .item input').first.fill('120000')
 p.locator('#cdApply').click()
 def check():
  v=e("""()=>{const doc=getContractVarsKar(1);const html=htmlСпецификацииДоговора(1);return [doc.contractTotal,doc.paymentRows.reduce((a,b)=>a+b.amount,0),new DOMParser().parseFromString(html,'text/html').body.textContent.replace(/\\s/g,'').includes('5392657'),cdPart(['engineering']),cdPart(['interior','steam'])]}""")
  print(v)
  assert v[1:]==[5392657,True,{'base':1490000,'cut':0},{'base':3017715,'cut':60354}]
 check()
 e('restoreState(structuredClone(collectState()))');p.wait_for_timeout(800);check()
 e("printSelectContract(1,false);togglePrintSection('engineering',true);cdOpenSettings()")
 verify(7002657,120000,6882657,3017715,9840018)
 e("cdDialog.close();printSelectContract(2,false);togglePrintSection('steam',false);cdOpenSettings()")
 print(p.locator('#cdDialog').inner_text())
 assert e("cdPart(разделыДляДоговора(contractsConfig[1])).base")==2800000
 b.close()
