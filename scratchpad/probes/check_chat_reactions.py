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
PICKER = ".pc-react-picker button:visible"
MOCK = """({code, mid}) => {
  const t = window.__ТАБЛИЦЫ;
  t.preset_messages = t.preset_messages.slice(0,3);
  t.preset_messages[0].body = 'Добавим водосток со стороны террасы?';
  t.preset_messages[1].body = 'Да, уже включил в расчёт.';
  t.preset_messages[2].body = 'Спасибо! Согласую с заказчиком.';
  t.preset_messages.forEach((m,i) => m.created_at = new Date(Date.now()-(4-i)*60000).toISOString());
  const state = window.reactionFixture = {
    rows: [{message_id:mid, user_id:'u-коллега', reaction:'like'}],
    reads:0, writes:[], errors:[], reject:false
  };
  const original = _sb.from.bind(_sb);
  _sb.from = name => name !== 'test_chat_reactions' ? original(name) : {
    select(cols) {
      return {eq(field,value) {
        if (field !== 'code' || value !== code || cols.replaceAll(' ','') !== 'message_id,user_id,reaction')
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
    upsert(row, options) {
      return {select(cols) { return {async single() {
        if (cols !== 'reaction' || options?.onConflict !== 'message_id,user_id' ||
            row.code !== code || row.message_id !== mid || row.user_id !== _sbUser.id)
          state.errors.push('wrong write');
        state.writes.push(row.reaction);
        if (state.reject) return {data:null,error:{message:'Проба отказа'}};
        state.rows = state.rows.filter(r=>r.user_id!==row.user_id || r.message_id!==row.message_id);
        state.rows.push({message_id:mid,user_id:row.user_id,reaction:row.reaction});
        return {data:{reaction:row.reaction},error:null};
      }}}};
    }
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
        activate(bubble)
        expect(picker).to_have_count(6)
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
    expect(mine).to_contain_text("2")
    open_picker()
    if (width, dark) in [(390, True), (1440, False)]:
        page.mouse.move(0, 0)
        page.screenshot(path=SHOTS / f"chat-reactions-{width}.png", animations="disabled")
    activate(picker.first)
    expect(chips).to_have_count(2)
    expect(mine).to_have_count(1)
    chat.вкладка(page, "c")
    chat.вкладка(page, "m")
    expect(mine).to_have_count(1)
    activate(mine)
    expect(mine).to_have_count(0)
    expect(chips).to_have_count(1)
    state = page.evaluate("reactionFixture")
    assert not state["errors"] and state["reads"] > 0, state
    assert state["writes"][0] == "like" and state["writes"][1] == "ok", state
    assert state["writes"][2:] == [None], state
    assert state["rows"][0]["user_id"] == "u-коллега" and state["rows"][0]["reaction"] == "like"
    page.evaluate("reactionFixture.reject=true")
    activate(chips)
    page.wait_for_function("reactionFixture.writes.length === 4")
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
    assert page.evaluate("reactionFixture.writes.length") == 4
    assert page.evaluate("""() => {
      const list=document.querySelector('#pcChatList');
      return list.scrollWidth<=list.clientWidth+1 && document.documentElement.scrollWidth<=innerWidth+1;
    }""")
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
