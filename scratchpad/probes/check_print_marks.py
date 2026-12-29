"""Offline, synthetic data and sample marks. BM_LIBS as in check_split_pdf."""
from pathlib import Path
import os,fitz
from playwright.sync_api import sync_playwright
import check_shared_lock_btn as fixture
from check_capture_fonts import load_fonts
from check_chat_print_layout import library
root=Path(__file__).resolve().parents[2]
url='https://test.calculator.baniamsk.ru/'
def check(b):
 p=b.new_page(viewport=dict(width=1440,height=920),service_workers='block',has_touch=True)
 p.set_default_timeout(12000)
 errors=[]
 p.on('pageerror',lambda err:errors.append(str(err)[:140]))
 p.route('**/*',lambda r:r.fulfill(path=root/'index.html') if r.request.url==url else r.abort())
 load_fonts(p)
 p.route('**/assets/fonts/*.woff2',lambda r:r.fulfill(path=root/'assets/fonts'/r.request.url.split('/')[-1],content_type='font/woff2'))
 p.route('**/assets/vendor/qrcode-1.4.4.js',lambda r:r.fulfill(path=root/'assets/vendor/qrcode-1.4.4.js'))
 p.route('**/jspdf.umd.min.js',lambda r:r.fulfill(path=library('jspdf/dist/jspdf.umd.min.js','jspdf/package/dist/jspdf.umd.min.js')))
 p.route('**/html2canvas.min.js',lambda r:r.fulfill(path=library('html2canvas/dist/html2canvas.min.js','h2c/package/dist/html2canvas.min.js')))
 p.add_init_script(fixture.ЗАГЛУШКА+'\n'+fixture.ТАБЛИЦЫ_JS+";Object.assign(__ТАБЛИЦЫ.profiles[0],{role:'admin',is_active:true})")
 p.goto(url,timeout=90000,wait_until='domcontentloaded')
 p.wait_for_function('window._sbProfile&&!!_sbUser&&PROJECTS.length',timeout=45000)
 e=p.evaluate
 e("""async()=>{
 await loadSbProfile();applyUiStyle('blank',false);applyTone('bmsk',false);selectProjectOption(0);
 await new Promise(r=>setTimeout(r,850));
 document.getElementById('contractNumber').value='71452';
 document.getElementById('managerName').value='Иванов Иван';
 document.getElementById('loginScreen').style.display='none';
 document.getElementById('pricingErrorScreen')?.style.setProperty('display','none');
 document.getElementById('cashDiscountCheck').checked=false;calc();openPrintPreview();
 _sb.functions={invoke:async(name,{body})=>{
   const c=document.createElement('canvas'),ctx=c.getContext('2d');c.width=230;c.height=body.stamp?230:155;
   ctx.fillStyle=ctx.strokeStyle='#224bc0';ctx.lineWidth=4;ctx.font='bold 32px Arial';ctx.fillText('ОБРАЗЕЦ',32,c.height/2);
   if(body.stamp){ctx.beginPath();ctx.arc(115,115,105,0,2*Math.PI);ctx.stroke()}
   return {data:{[body.stamp?'stamp':'signature']:c.toDataURL()}}}};
 window.alerts=[];showToast=s=>alerts.push(s);window.confirm=()=>true;
 }""")
 p.wait_for_timeout(1400)
 print(e('[markAccess(),paymentMode(),previewEntity,appSettings.signatoryName,appSettings.contractorName,документыКомплекта().map(x=>x.к)]'),errors)
 def toggle(kind,field):
  loc=p.locator(f'[data-marks="{kind}"] [data-mark="{field}"]:visible')
  loc.check();p.wait_for_function("!document.querySelector('.print-marks[aria-busy]')")
  assert loc.is_checked(),e('alerts')
 for w,h in [(1440,920),(834,1112),(390,844)]:
  p.set_viewport_size(dict(width=w,height=h))
  def shot(k):
   p.wait_for_timeout(460)
   if os.getenv('BM_SHOTS'):p.screenshot(path=Path(os.environ['BM_SHOTS'])/f'kitmarks-{w}-{k}.png')
  e("()=>{printMarks.clear();setPreviewEntity('spec');закрытьКомплект();переключитьКомплект()}")
  assert p.locator('#printAllMenu [data-marks]').count()==1
  assert p.locator('#printAllMenu [data-mark]').count()==2
  toggle('batch','signature');toggle('batch','stamp');shot('batch')
  assert e("""()=>{
    const all=документыКомплекта(),key=paymentMode();
    const saved=[..._комплектСнято];
    try{
      for(const x of all) if(x.к!==key)_комплектСнято.add(x.к);
      обновитьКомплектНаМесте();
      const marks=batchMarks([{к:key},{к:'consent'}]);
      return !document.querySelector('#printAllMenu [data-marks]').hidden &&
        marks.size===1 && marks.get(key)===currentMarks('batch') && !currentMarks(key);
    }finally{
      _комплектСнято.clear();saved.forEach(x=>_комплектСнято.add(x));обновитьКомплектНаМесте();
    }
  }""")
  e("()=>{закрытьКомплект();openPayment();switchPaymentMode('invoice')}")
  toggle('invoice','signature');toggle('invoice','stamp');shot('invoice')
  assert e("htmlОткрытогоДокумента().includes('vega-signature') && htmlОткрытогоДокумента().includes('vega-stamp')")
  e("switchPaymentMode('cash')")
  assert not e("!!currentMarks('cash')")
  assert e('''()=>{
    const profile=window._sbProfile,role=profile.role,active=profile.is_active;
    try{
      for(const r of ['manager','editor','admin','specialist']){
        profile.role=r;
        const ok=['admin','specialist'].includes(r);
        if(markAccess('cash')!==ok || !!markControls('cash','')!==ok ||
           batchMarks([{к:'cash'}]).has('cash')!==ok)return false;
      }
      profile.role='admin';profile.is_active=false;
      return !markAccess('cash')&&!currentMarks('cash');
    }finally{profile.role=role;profile.is_active=active}
  }''')
  shot('cash-off')
  toggle('cash','signature');shot('cash-sign')
  toggle('cash','stamp');shot('cash')
  sig=p.locator('[data-marks="cash"] [data-mark="signature"]:visible')
  sig.uncheck()
  assert e("!htmlОткрытогоДокумента().includes('vega-signature') && htmlОткрытогоДокумента().includes('vega-stamp')")
  shot('cash-stamp')
  toggle('cash','signature')
  p.wait_for_timeout(500)
  frame=p.frame_locator('#contractPreviewDoc iframe')
  frame.locator('.rc .mp .vega-stamp').wait_for(state='attached')
  p.locator('#contractPreviewDoc iframe').evaluate("el=>el.scrollIntoView({block:'end'})")
  shot('cash-sheet')
  p.locator('[data-marks="cash"]').evaluate("el=>el.scrollIntoView({block:'center'})")
  assert e("""()=>{
    const docs=[{к:'cash'},{к:'invoice'},{к:'contract-1'}], saved=currentMarks('batch');
    const all=batchMarks(docs);
    printMarks.delete(markKey('batch'));
    const independent=batchMarks(docs).size===0 && currentMarks('invoice') && currentMarks('cash');
    printMarks.set(markKey('batch'),saved);
    return !!independent && docs.every(x=>all.get(x.к)===saved);
  }""")
  print(w,errors,e('alerts'))
  for k in ['cash','invoice','spec','contract-1','rules','consent']:
   print(k,e("""async k=>{const h=await htmlДокументаКомплекта(k);try{const html=markDocument(h,k,currentMarks('batch'));return [html.length,(html.match(/vega-signature/g)||[]).length,(html.match(/vega-stamp/g)||[]).length]}catch(err){return String(err)}}""",k))
  assert e("""()=>{const d=new DOMParser().parseFromString(htmlОткрытогоДокумента(),'text/html');return d.querySelectorAll('.rc .mp .vega-stamp').length===1 &&
    d.querySelectorAll('.vega-stamp').length===1 &&
    [...d.querySelectorAll('.sg:not([data-accountant])')].every(x=>!x.querySelector('img')&&!x.querySelector('.n').textContent.trim()) &&
    d.querySelectorAll('.sg .vega-signature').length===2&&[...d.querySelectorAll('.sg .vega-signature')].every(i=>i.closest('.sg').innerText.includes('бухгалтер'))}""")
  if w==1440:
   e("printMarks.delete(markKey('cash'));printMarks.delete(markKey('invoice'))")
   with p.expect_download(timeout=60000) as download:
    print(e("""async()=>{const d=документыКомплекта().filter(x=>['contract-1','spec','spec-1','cash'].includes(x.к));await downloadMarkedBatch(d,batchMarks(d));return alerts}"""))
   file=download.value.path()
   with fitz.open(file) as doc:
    print('pages',len(doc))
    widths=sorted(round((item['bbox'][2]-item['bbox'][0])*25.4/72,1) for item in doc[-1].get_image_info() if item['width']==230)
    assert widths==[28,28,39.6],widths
   if os.getenv('BM_SHOTS'):download.value.save_as('/tmp/kitmarks-test.pdf')
   e("switchPaymentMode('invoice')")
   with p.expect_download(timeout=60000) as down:
    e("""async()=>{const d=документыКомплекта().filter(x=>x.к==='invoice');await скачатьКомплектPDF(d,batchMarks(d))}""")
   if os.getenv('BM_SHOTS'):down.value.save_as('/tmp/kitmarks-invoice.pdf')
   e("document.getElementById('pdfBatch').close()")
  if os.getenv("FAST"):break
 e("closePrintPreview()")
 assert e('printMarks.size===0')
 assert not errors,errors
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
 check(b);b.close()
