"""Локальный чат с двумя участниками. Записи разрешены только в памяти страницы.

BM_CHROMIUM=/usr/bin/chromium BM_SHOTS=/tmp python3 scratchpad/probes/check_chat_reactions.py
"""
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

import check_preset_chip as chip
import check_preset_chat as chat

SHOTS = Path(os.getenv("BM_SHOTS", "/tmp"))
MID = "33333333-3333-4333-8333-333333333333"
PICKER = ".pc-react-picker .pc-react-option:visible"
MOCK = """({code, mid}) => {
  localStorage.setItem('bmsk.reactions.'+_sbUser.id,JSON.stringify(['smile','laugh','❤️']));
  const t = window.__ТАБЛИЦЫ;
  t.preset_messages = t.preset_messages.slice(0,3);
  t.preset_messages[0].body = 'Добавим водосток со стороны террасы?';
  t.preset_messages[1].body = 'Да, уже включил в расчёт.';
  t.preset_messages[2].body = 'Спасибо! Согласую с заказчиком.';
  t.preset_messages.forEach((m,i) => m.created_at = new Date(Date.now()-(4-i)*60000).toISOString());
  const state = window.reactionFixture = {
    rows: [{message_id:mid, user_id:'u-коллега', earlier:['smile','❤️'], reaction:'like'}],
    reads:0, writes:[], errors:[], reject:false
  };
  const original = _sb.from.bind(_sb);
  _sb.from = name => name !== 'test_chat_reactions' ? original(name) : {
    select(cols) {
      return {eq(field,value) {
        if (field !== 'code' || value !== code || cols.replaceAll(' ','') !== 'message_id,user_id,reaction,earlier')
          state.errors.push('wrong query');
        state.reads++;
        const order = [];
        return {
          order(key){order.push(key);return this},
          async range(a,b){
            if(order.join()!=='message_id,user_id' || a!==0 || b!==499)
              state.errors.push('wrong pagination');
            return {data:structuredClone(state.rows.slice(a,b+1)), error:null};
          }
        };
      }};
    },
  };
  const rpc = _sb.rpc?.bind(_sb);
  _sb.rpc = async (name,args)=>{
    if(name!=='test_set_chat_reaction') return rpc(name,args);
    const {p_code,p_message,p_reaction,p_add}=args;
    if(p_code!==code || p_message!==mid) state.errors.push('wrong write');
    state.writes.push(p_add?p_reaction:null);
    if(state.delay) await new Promise(resolve=>setTimeout(resolve,state.delay));
    if(state.reject) return {data:null,error:{message:'Проба отказа'}};
    const user_id=_sbUser.id;
    const prev=state.rows.find(r=>r.user_id===user_id && r.message_id===mid);
    let ids=prev?.reaction?[...prev.earlier,prev.reaction]:[];
    if(p_add && !ids.includes(p_reaction)) ids=[...ids,p_reaction].slice(-3);
    if(!p_add) ids=ids.filter(x=>x!==p_reaction);
    state.rows=state.rows.filter(r=>r!==prev);
    state.rows.push({message_id:mid,user_id,reaction:ids.at(-1)||null,earlier:ids.slice(0,-1)});
    return {data:ids,error:null};
  };
}"""


def prepare(page, url, dark):
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(url) else route.abort())
    page.add_init_script(chip.ЗАГЛУШКА + "\n" + chip.ТАБЛИЦЫ_JS)
    page.goto(url + "index.html")
    page.wait_for_function("window._sbProfile && !!_sbUser")
    page.evaluate("""dark => {
      const err = document.getElementById('pricingErrorScreen');
      if (err) err.style.display = 'none';
      applyUiStyle('blank',false);
      document.body.classList.toggle('dark',dark);
      selectProjectOption(0);
    }""", dark)
    page.locator("#presetChip .pc-body").click()
    page.locator("#presetChipCard .pc-save").click()
    page.locator("#pcName").press("Enter")
    page.wait_for_function("() => loadAllPresets()[activePresetId]?.shortCode")
    page.wait_for_timeout(2600)  # Дождаться завершения автосохранения как в check_preset_chat.
    code = page.evaluate("loadAllPresets()[activePresetId].shortCode")
    page.evaluate(chat.ДАННЫЕ_ЧАТА, code)
    page.evaluate(MOCK, {"code":code, "mid":MID})
    chat.открыть(page)
    chat.вкладка(page, "m")


def check(page, width, dark):
    message = page.locator(f'.pc-chm[data-mid="{MID}"]')
    bubble = page.locator(f'[data-react-id="{MID}"]')
    mine = message.locator('.pc-react-chip[aria-pressed="true"]')
    chips = message.locator(".pc-react-chip")
    picker = page.locator(PICKER)

    def activate(element):
        element.tap() if width < 500 else element.click()

    def open_picker():
        activate(bubble.locator(".pc-chx"))
        expect(picker).to_have_count(6)
        expect(page.locator(".pc-chmenu")).to_have_count(0)
        assert picker.evaluate_all("""buttons => buttons.every(b=>{
          const r=b.getBoundingClientRect();
          return r.left>=0 && r.right<=innerWidth && r.top>=0 && r.bottom<=innerHeight
            && b.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
        })"""), "часть реакций недоступна"

    bubble.wait_for(state="visible")
    expect(chips).to_have_count(1)
    expect(mine).to_have_count(0)
    open_picker()
    page.keyboard.press("Escape")
    expect(picker).to_have_count(0)
    activate(chips)
    expect(mine).to_have_count(1)
    expect(mine.locator(".pc-react-face")).to_have_count(2)
    assert mine.get_attribute("aria-label").startswith("Поддерживаю, 2,")
    assert mine.evaluate("el=>getComputedStyle(el).boxShadow==='none' && getComputedStyle(el).borderTopWidth==='0px'")
    open_picker()
    if (width, dark) in [(390, True), (1440, False)]:
        page.mouse.move(0, 0)
        page.screenshot(path=SHOTS / f"chat-reactions-{width}.png", animations="disabled")
    activate(picker.first)
    expect(chips).to_have_count(2)
    expect(mine).to_have_count(2)
    open_picker()
    assert mine.evaluate_all("bs=>bs.every(b=>getComputedStyle(b).backgroundColor==='rgb(55, 135, 237)')")
    def check_selection():
        chosen = page.locator('.pc-react-option[aria-pressed="true"]')
        expect(chosen).to_have_count(2)
        assert chosen.evaluate_all("""bs=>bs.every(b=>{
          const s=getComputedStyle(b), bg=getComputedStyle(b,'::before')
          return s.boxShadow==='none' && s.borderTopWidth==='0px' && bg.width===bg.height &&
            parseFloat(bg.width)>=30 && bg.backgroundColor!=='rgba(0, 0, 0, 0)'
        })""")
    check_selection()
    activate(page.locator('[aria-label="Все реакции"]'))
    check_selection()
    page.mouse.move(0,0)
    page.screenshot(path=SHOTS / f"selected-{width}-{int(dark)}.png",animations="disabled")
    activate(page.locator('.pc-react-grid [data-reaction="check"]'))
    expect(mine).to_have_count(3)
    chat.вкладка(page, "c")
    chat.вкладка(page, "m")
    expect(mine).to_have_count(3)
    if width in (390,320):
        assert chips.evaluate_all("bs=>new Set(bs.map(b=>b.offsetTop)).size===1"), "перенос реакций"
        page.screenshot(path=SHOTS / f"chips-{width}-{int(dark)}.png", animations="disabled")
    if width==390 and dark:
        page.screenshot(path=SHOTS / "three-reactions.png",animations="disabled")
    open_picker()
    expect(page.locator(".pc-react-picker [aria-pressed=true]")).to_have_count(3)
    activate(picker.nth(3))
    expect(mine).to_have_count(3)
    expect(chips).to_have_count(4)
    expect(message.locator('.pc-react-chip[data-reaction="like"] .pc-react-face')).to_have_count(1)
    for item in ("check","ok","right"):
        activate(message.locator(f'.pc-react-chip[data-reaction="{item}"]'))
    expect(mine).to_have_count(0)
    expect(chips).to_have_count(1)
    state = page.evaluate("reactionFixture")
    assert not state["errors"] and state["reads"] > 0, state
    assert state["writes"][0] == "like" and state["writes"][1] == "ok", state
    assert state["writes"][2:] == ["check","right",None,None,None], state
    assert state["rows"][0]["user_id"] == "u-коллега" and state["rows"][0]["reaction"] == "like"
    page.evaluate("reactionFixture.reject=true")
    activate(chips)
    page.wait_for_function("reactionFixture.writes.length === 8")
    expect(mine).to_have_count(0)
    expect(chips).to_have_count(1)
    for key in ["reply", "flag", "done"]:
        expect(message.locator(f'[data-act="ch-{key}"]')).to_be_visible()
    activate(message.locator('[data-act="ch-reply"]'))
    page.locator('[data-act="ch-reply-x"]').click()
    expect(picker).to_have_count(0)
    for key in ["flag", "done"]:
        message.locator(f'[data-act="ch-{key}"]').press("Enter")
        message.locator('[data-act="ch-flag-undo"]').press("Enter")
    assert page.evaluate("reactionFixture.writes.length") == 8
    assert page.evaluate("""() => {
      const list=document.querySelector('#pcChatList');
      return list.scrollWidth<=list.clientWidth+1 && document.documentElement.scrollWidth<=innerWidth+1;
    }""")
    page.evaluate("reactionFixture.reject=false")
    page.wait_for_selector("#toastMsg.show",state="hidden",timeout=9000)
    open_picker()
    activate(page.locator('[aria-label="Все реакции"]'))
    grid = page.locator('.pc-react-grid')
    expect(grid.locator('button')).to_have_count(30)
    if (width,dark) in [(390,True),(320,False),(1440,False)]:
        page.screenshot(path=SHOTS / f"work30-{width}.png", animations="disabled")
    seen = grid.locator("button").evaluate_all("bs=>bs.map(b=>b.dataset.reaction)")
    assert len(set(seen))==30 and seen[:6]==["ok","like","check","right","❓","⚠️"]
    assert not set(seen).intersection({"smile","laugh","❤️","🎉","😘","💋"})
    assert grid.evaluate("el=>el.scrollWidth<=el.clientWidth+1")
    brand = page.locator('.pc-react-tabs [data-reaction="bmsk"]')
    expect(brand).to_have_accessible_name("Баня МСК")
    activate(brand)
    expect(mine).to_have_attribute("data-reaction","bmsk")
    open_picker()
    activate(page.locator('[aria-label="Все реакции"]'))
    expect(brand).to_have_attribute("aria-pressed","true")
    expect(grid.locator("button")).to_have_count(30)
    if (width,dark) in [(390,True),(320,False),(1440,False)]:
        page.screenshot(path=SHOTS / f"brand-{width}.png", animations="disabled")
    activate(brand)
    expect(mine).to_have_count(0)
    open_picker()
    activate(page.locator('[aria-label="Все реакции"]'))
    activate(grid.locator('[data-reaction="📷"]'))
    expect(mine).to_have_attribute("data-reaction","📷")
    page.wait_for_function("reactionFixture.writes.at(-1)==='📷'")
    open_picker()
    activate(page.locator('[aria-label="Все реакции"]'))
    activate(page.locator('.pc-react-tabs [data-tab="1"]'))
    expect(grid.locator("button").first).to_have_attribute("data-reaction","📷")
    expect(grid.locator('[data-reaction="smile"],[data-reaction="laugh"],[data-reaction="❤️"]')).to_have_count(0)
    activate(grid.locator("button").first)
    expect(mine).to_have_count(0)
    bubble.dispatch_event("pointerdown", {"pointerType":"touch", "clientX":150, "clientY":450})
    expect(message.locator(".pc-chmenu")).to_be_visible()
    expect(page.locator(".pc-react-picker")).to_have_count(0)
    bubble.dispatch_event("pointerup", {"pointerType":"touch"})
    assert message.evaluate("""m=>{
      const list=m.closest('#pcChatList').getBoundingClientRect();
      return m.querySelector('.pc-chmenu').getBoundingClientRect().top>=list.top-1 &&
        m.querySelector('.pc-chmenu').getBoundingClientRect().bottom<=list.bottom+1;
    }"""), "действия при удержании оказались за краем чата"
    page.keyboard.press("Escape")
    page.evaluate("""id=>{
      reactionFixture.delay=40;
      for(const key of ['ok','like','right','check','right']) изменитьРеакцию(id,key);
    }""", MID)
    page.wait_for_function("id=>!_реакции.пишем.has(id)",arg=MID)
    expect(mine).to_have_count(2)
    assert page.evaluate("reactionFixture.rows.at(-1).earlier")==["like"]
    assert page.evaluate("reactionFixture.rows.at(-1).reaction")=="check"
    print(width, "dark" if dark else "light", "OK")


def main():
    server, port = chip.сервер()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=chip.хром(), args=["--no-sandbox"])
            for width, dark in [(390,True), (1440,False), (320,False), (320,True), (390,False), (1440,True)]:
                page = browser.new_page(viewport={"width":width, "height":844 if width < 500 else 950},
                                        service_workers="block", has_touch=width < 500)
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.set_default_timeout(6500)
                prepare(page, f"http://127.0.0.1:{port}/", dark)
                check(page, width, dark)
                assert not errors, errors
                page.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
