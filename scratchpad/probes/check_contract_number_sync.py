"""Полный номер в документах после загрузки и при повторном вводе."""
from check_shared_lock_btn import ЗАГЛУШКА, ТАБЛИЦЫ_JS, сервер, хром
from playwright.sync_api import sync_playwright

def run(tab):
    tab.evaluate("""()=>{
      const state=collectState();
      state.contractNumber='60110691';
      state.contractData.cdContractNumKar='601-КАР';
      state.contractData.cdContractNumO='601-ОТД';
      _sharedPresets=[{short_code:'314159',name:'Дом',author_id:'other',is_public:true,
        locked:false,state,...splitStateToGranular(state)}];
      openSharedPreset('314159');
    }""")
    tab.wait_for_timeout(650)
    check="""number=>{
      const main=getContractVarsKar(1), finish=getContractVarsKar(2);
      const kar=number+'-КАР', otd=number+'-ОТД';
      const check=(html,expected)=>{
        const doc=new DOMParser().parseFromString(html,'text/html');
        const text=doc.body.textContent;
        for(const n of expected) if(!text.includes(n)) throw Error('Нет номера '+n);
        if (/\b601-(КАР|ОТД)/.test(text)) throw Error('Остался старый номер');
      };
      if(main.contractNumKar!==kar || finish.contractNumKar!==otd)
        throw Error([main.contractNumKar,finish.contractNumKar].join(', '));
      check(buildContractHtmlKar(main),[kar]);
      check(buildContractHtmlKar(finish),[otd]);
      check(buildRulesHtml(main),[kar,otd]);
      check(buildConsentHtml(main),[number]);
      if(buildContractPreviewData('kar').contractNum!==kar ||
         buildContractPreviewData('otd').contractNum!==otd) throw Error('Выгрузка');
      openContractDataModal();
      if(cdContractNumKar.value!==kar || cdContractNumO.value!==otd) throw Error('Данные договора');
      closeContractDataModal();
    }"""
    tab.evaluate(check,'60110691')
    tab.locator('#contractNumber').fill('71234567',force=True)
    tab.evaluate(check,'71234567')
    tab.evaluate("""()=>{cdContractNumO.value='77-А';saveContractData()}""")
    tab.locator('#contractNumber').fill('81234567',force=True)
    assert tab.evaluate('getContractVarsKar(2).contractNumKar')=='77-А'
    assert tab.evaluate('getContractVarsKar(1).contractNumKar')=='81234567-КАР'

if __name__=='__main__':
    server,port=сервер()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=хром(),args=['--no-sandbox'])
            url=f'http://127.0.0.1:{port}/'
            for width in (390,1440):
                tab=browser.new_page(viewport={'width':width,'height':900})
                tab.route('**/*',lambda r:r.continue_() if r.request.url.startswith(url) else r.abort())
                tab.add_init_script(ЗАГЛУШКА+'\n'+ТАБЛИЦЫ_JS)
                tab.goto(url)
                tab.wait_for_timeout(1700)
                run(tab)
                print(width,'OK',flush=True)
                tab.close()
            browser.close()
    finally:
        server.shutdown()
