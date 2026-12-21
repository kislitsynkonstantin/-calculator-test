"""Права специалиста в общем пресете, включая состав записываемых данных."""
from check_shared_lock_btn import ЗАГЛУШКА, ТАБЛИЦЫ_JS, сервер, хром
from playwright.sync_api import sync_playwright

SETUP = """own => {
  _sbProfile.role = 'specialist';
  const state = collectState();
  state.contractNumber = '';
  const row = {short_code:'314159', author_id:own ? _sbUser.id : 'other',
    author_name:'Автор', is_public:true, name:'Проба', locked:false,
    state, ...splitStateToGranular(state)};
  window.__ТАБЛИЦЫ.preset_links = [structuredClone(row)];
  _sharedPresets = [row];
  openSharedPreset(row.short_code);
}"""
CHECK_FIELDS = """async () => {
  const test = (condition, name) => {if (!condition) throw Error(name)};
  const blocked = (selector,type='click') => {
    const el = document.querySelector(selector);
    test(el, selector);
    return !el.dispatchEvent(new Event(type,{cancelable:true,bubbles:true}));
  };
  for (const id of ['#techSelectTrigger','#projectSelectTrigger','#discountPctInput',
                    '#cashDiscountCheck','#komplApplyBtn','#globalHideBtn','#paymentPlanBody','#optionSections']) {
    test(blocked(id,'beforeinput'),id+' открыт');
  }
  for (const id of ['#managerName','#clientName','#contractNumber','#contractDate','#cdEmail','#imageCanvas']) {
    test(!blocked(id,'beforeinput'),id+' заблокирован');
  }
  const row = window.__ТАБЛИЦЫ.preset_links[0];
  row.spec_state.totalNum = row.state.totalNum = 987654;
  row.requisites.kbAreas = row.state.kbAreas = {roof:123};
  const discount = JSON.stringify(row.discount);
  const input = document.getElementById('contractNumber');
  input.value='87654321';
  input.dispatchEvent(new Event('input',{bubbles:true}));
  document.getElementById('btnContractData').click();
  const email = document.getElementById('cdEmail');
  email.value='test@example.org';
  email.dispatchEvent(new Event('input',{bubbles:true}));
  closeContractDataModal();
  canvasAddImageAt('https://example.org/test.jpg', 12, 14, 300, 200);
  холстИзменился();
  togglePrintImages();
  await collabWriteSection('disc');
  await collabWriteSection('spec');
  await new Promise(r=>setTimeout(r,2100));
  test(row.requisites.contractNumber==='87654321' && row.state.contractData.cdEmail===email.value,'реквизиты');
  test(row.spec_state.canvasImageUrls?.[0]?.left===12 && row.state.canvasImageUrls?.[0]?.top===14,'снимок');
  test(row.spec_state.printDoc.images===printImagesEnabled,'печать снимка');
  test(row.spec_state.totalNum===987654 && row.state.totalNum===987654,'сумма');
  test(row.requisites.kbAreas.roof===123 && JSON.stringify(row.discount)===discount,'площади и скидка');
"""
CHECK = CHECK_FIELDS + """
  _sharedPresets[0].locked=true;
  test(!blocked('#contractNumber','beforeinput') && !blocked('#imageCanvas','beforeinput'),'замок');
  _sharedPresets[0].locked=false;
  for (const role of ['editor','manager','admin']) {
    _sbProfile.role=role;
    test(!blocked('#discountPctInput','beforeinput'),role);
  }
  _sbProfile.role='specialist';
  exitSharedMode();
  test(!blocked('#techSelectTrigger','beforeinput'),'личный расчёт');
}"""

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
                page.evaluate(SETUP,width==1440)
                page.wait_for_timeout(2500)
                page.evaluate(CHECK)
                print(width,'OK',flush=True)
                page.close()
            browser.close()
    finally:
        server.shutdown()
