"""Offline, synthetic chat. BM_CHROMIUM=/usr/bin/chromium python3 scratchpad/probes/check_chat_unread.py"""
from playwright.sync_api import sync_playwright, expect
import check_preset_chat as chat
import check_preset_chip as chip

EVENT = """opts => {
  const code = _чат.код;
  const handlers = __КАНАЛЫ.filter(x=>!x.закрыт).flatMap(x=>x.слушатели).filter(
    s=>s.отбор?.table==='preset_messages' && s.отбор.filter==='code=eq.'+code);
  if (handlers.length!==1) throw Error('subscription count '+handlers.length);
  const msg = {code, kind:'msg',author_id:'u-коллега',body:'Проверка входящего', attachments:[],
    created_at:new Date().toISOString(), ...opts};
  handlers[0].об({eventType:'INSERT', new:msg});
}"""


def check(browser, port, width, dark):
    page, errors = chat.начать(browser, port, width, 844 if width < 500 else 950, dark)
    code = page.evaluate("() => пресетКарточки().код")
    assert code
    page.evaluate(chat.ДАННЫЕ_ЧАТА, code)
    page.evaluate('''() => {
        for (const row of __ТАБЛИЦЫ.events || []) row.created_at ??= new Date().toISOString();
    }''')
    chat.открыть(page)
    page.evaluate("() => загрузитьСводкуПресета(true)")
    if width < 500:
        session = page.context.new_cdp_session(page)
        session.send("Emulation.setTouchEmulationEnabled", {"enabled":True,"maxTouchPoints":1})
    page.evaluate("() => загрузитьЧат(true,true)")
    badge = page.locator('#pcTab-m .pc-cnt-chat')
    expect(badge).to_have_text('2')
    assert badge.evaluate(r"""el=>{
      const s=getComputedStyle(el), box=el.getBoundingClientRect();
      const [r,g,b]=s.backgroundColor.match(/\d+/g).map(Number);
      return box.width===box.height && s.borderRadius==='50%' && g>r && g>b &&
             box.right < el.closest('.pc-card').getBoundingClientRect().right;
    }""")
    page.mouse.move(1,1)
    page.screenshot(path=chat.СНИМКИ / f'unread-{width}.png', animations='disabled')
    chat.вкладка(page,'l')
    for item in [dict(id='event',kind='event'),dict(id='mine',author_id='u-проба'),
                 dict(id='gone',deleted_at='2026-12-22'),dict(id='other',code='000000')]:
        page.evaluate(EVENT,item)
    expect(badge).to_have_text('2')
    page.evaluate(EVENT,dict(id='new'))
    page.evaluate(EVENT,dict(id='new'))
    expect(badge).to_have_text('3')
    chat.вкладка(page,'c')
    page.evaluate(EVENT,dict(id='new',deleted_at='2026-12-22'))
    expect(badge).to_have_text('2')
    page.mouse.move(1,1)
    page.screenshot(path=chat.СНИМКИ / f'unread-check-{width}.png', animations='disabled')
    assert page.evaluate('__ЧИТАЛ.length')==0
    chat.вкладка(page,'m')
    expect(badge).to_have_count(0)
    assert page.evaluate('__ЧИТАЛ.length')==1
    page.evaluate("Object.defineProperty(document,'hidden',{configurable:true,value:true})")
    page.evaluate(EVENT,dict(id='background'))
    assert page.evaluate('__ЧИТАЛ.length')==1
    page.evaluate("delete document.hidden; document.dispatchEvent(new Event('visibilitychange'))")
    page.wait_for_function('__ЧИТАЛ.length===2')
    chat.вкладка(page,'p')
    expect(badge).to_have_count(0)
    page.evaluate(EVENT,dict(id='last'))
    expect(badge).to_have_text('1')
    page.evaluate('''() => {
      for(let i=0;i<100;i++) _чат.сообщения.push({id:'batch'+i, author_id:'u-коллега', created_at:new Date().toISOString()});
      заполнитьКарточкуЗначка();
    }''')
    expect(badge).to_have_text('99+')
    assert badge.evaluate('''el=>el.scrollWidth<=el.clientWidth+1 &&
      el.getBoundingClientRect().right <= el.closest('.pc-card').getBoundingClientRect().right''')
    chat.вкладка(page,'m')
    page.evaluate("document.getElementById('pcChatList').scrollTop=1000000")
    expect(badge).to_have_count(0)
    page.evaluate("""() => {
      const list=document.getElementById('pcChatList');
      list.scrollTop=0;
      if(list.scrollHeight<=list.clientHeight) throw Error('expected scrollable chat');
      window.readAttempts=0;
      __RPC.preset_chat_read = () => {if (++readAttempts===1) throw Error('offline'); return null};
    }""")
    page.evaluate('''() => {
      const input = document.getElementById('pcChatText');
      input.focus({preventScroll:true});
      window.chatTop = document.getElementById('pcChatList').scrollTop;
    }''')
    page.evaluate(EVENT,dict(id='while-up'))
    expect(badge).to_have_text('1')
    assert page.evaluate('readAttempts')==0
    assert page.evaluate("document.activeElement.id==='pcChatText' && document.getElementById('pcChatList').scrollTop===chatTop")
    page.screenshot(path=chat.СНИМКИ / f'unread-active-{width}.png', animations='disabled')
    page.evaluate("document.getElementById('pcChatList').scrollTop=1000000")
    page.wait_for_function('readAttempts===1')
    page.evaluate('() => {for(let i=0;i<10;i++) отметитьЧатПрочитанным()}')
    assert page.evaluate('readAttempts')==1
    expect(badge).to_have_text('1')
    page.evaluate("() => {_чтениеЧата.до=0; return загрузитьЧат(true,true)}")
    expect(badge).to_have_count(0)
    assert page.evaluate('readAttempts')==2
    assert not errors, errors
    page.close()
    print(width, 'OK')


if __name__ == '__main__':
    server, port = chip.сервер()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=chip.хром(),args=['--no-sandbox'])
            browser.on('context',lambda ctx:ctx.route('**/*',lambda r:r.continue_() if
                r.request.url.startswith(f'http://127.0.0.1:{port}/') else r.abort()))
            for width, dark in [(390,True),(1440,False),(320,False)]:
                check(browser,port,width,dark)
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
