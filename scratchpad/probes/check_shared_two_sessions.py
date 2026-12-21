"""Две сессии с доставкой записей через обработчик Realtime, без живой базы."""
from playwright.sync_api import sync_playwright
from check_shared_lock_btn import ЗАГЛУШКА, ТАБЛИЦЫ_JS, сервер, хром

def open_tab(browser, url, user, width):
    tab = browser.new_page(viewport={'width':width,'height':900})
    tab.route('**/*',lambda r:r.continue_() if r.request.url.startswith(url) else r.abort())
    tab.add_init_script(ЗАГЛУШКА+'\n'+ТАБЛИЦЫ_JS)
    tab.goto(url)
    tab.wait_for_function('window._sbProfile && typeof collectState === "function"')
    tab.evaluate("""user=>{
      _sbUser.id=user;
      window.writes=[];
      const from=_sb.from.bind(_sb);
      _sb.from = name=>{
        const q=from(name);
        if (name==='preset_links') {
          const update=q.update.bind(q);
          q.update=patch=>{writes.push(structuredClone(patch));return update(patch)};
        }
        return q;
      };
      window.rebuilds=0;
      const restore=restoreState;
      restoreState=s=>{rebuilds++;return restore(s)};
    }""",user)
    return tab

def open_shared(tab,row):
    tab.evaluate("""row=>{
      window.__ТАБЛИЦЫ.preset_links=[structuredClone(row)];
      _sharedPresets=[row];
      openSharedPreset(row.short_code);
      rebuilds=0;
    }""",row)

def deliver(sender,receiver,row):
    sender.wait_for_timeout(2050)
    patches=sender.evaluate('writes.splice(0)')
    for patch in patches:
        row.update(patch)
        receiver.evaluate("""row=>{
          window.__ТАБЛИЦЫ.preset_links=[structuredClone(row)];
          приходОбщего({eventType:'UPDATE',old:{short_code:row.short_code},new:row});
        }""",row)
    print('writes', [list(p.keys())[:1] for p in patches],flush=True)
    return patches

def check(browser,url):
    a=open_tab(browser,url,'author',1440)
    b=open_tab(browser,url,'editor',390)
    row=a.evaluate("""()=>{
      const data=['Дом',1e6,2e6,3e6,1,'двускатная',45,0,0,null,null,null];
      const state={...collectState(),manager:'Менеджер',client:'Заказчик',thickness:1,
        project:{name:data[0],isCustom:true,data},customProjects:[{data,matrixOv:{}}]};
      return {short_code:'314159',author_id:'author',name:'Дом',author_name:'Автор',
        is_public:true,locked:false,state,...splitStateToGranular(state)};
    }""")
    open_shared(a,row)
    a.wait_for_timeout(2300)
    a.evaluate("writes.length=0; document.querySelector('#contractNumber').focus()")
    open_shared(b,row)
    first=deliver(b,a,row)
    echo=deliver(a,b,row)
    assert not first and not echo, 'Открытие вызвало запись'
    b.locator('#clientName').fill('Новый',force=True)
    edits=deliver(b,a,row)
    assert len(edits)==1 and 'requisites' in edits[0]
    assert a.locator('#clientName').input_value()=='Новый'
    assert a.evaluate("rebuilds===0 && document.activeElement.id==='contractNumber'")
    assert not deliver(a,b,row)
    a.evaluate("checkedOptions.probe=true; calc()")
    assert len(deliver(a,b,row))==1
    assert b.evaluate('rebuilds===1')
    assert not deliver(b,a,row), 'Входящая правка вызвала ответную запись'

if __name__=='__main__':
    srv,port=сервер()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=хром(),args=['--no-sandbox'])
            check(browser,f'http://127.0.0.1:{port}/')
            browser.close()
    finally:
        srv.shutdown()
