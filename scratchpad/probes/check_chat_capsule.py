"""Synthetic reaction snapshots. No connections outside the fixture server."""
from check_chat_reactions import prepare, chip, SHOTS, sync_playwright, expect, chat


def check(page, width, dark):
    page.wait_for_function('!!_реакции?.просмотрено')
    button = page.locator('.pc-react-news')
    expect(button).to_be_hidden()
    feed = page.locator('#pcChatList')
    page.evaluate("""async () => {
      const rows = __ТАБЛИЦЫ.preset_messages
      for(let i=0;i<8;i++)rows.push({...rows[1],id:'msg'+i,reply_to:null,
        created_at:new Date(Date.now()-(90-i*10)*1000).toISOString(),
        body:['Перенёс вход на террасу. Так оставляем?', 'Отправил комплект без ТЗ.',
        'Окна и двери проверил.', 'Планировка готова.', 'Согласуем сегодня?',
        'Добавил чертёж фундамента.', 'Заказчик подтвердил цвет кровли.', 'Проверь, пожалуйста, смету.'][i]})
      await загрузитьЧат(true,true)
    }""")
    height = feed.evaluate('e=>e.clientHeight')
    page.evaluate("""async () => {
      reactionFixture.rows.push({message_id:'msg0',user_id:'u-коллега',reaction:'like'},
        {message_id:'msg6',user_id:'u-коллега',reaction:'check'},
        {message_id:'msg1',user_id:_sbUser.id,reaction:'ok'})
      await загрузитьРеакции(_чат.код)
    }""")
    expect(button).to_have_text('2 новые реакции')
    assert height==feed.evaluate('e=>e.clientHeight')
    assert button.bounding_box()['width'] < feed.bounding_box()['width']
    y = button.bounding_box()['y']
    feed.evaluate('e=>e.scrollTop=0')
    page.wait_for_timeout(200)
    first = feed.locator('.pc-chm').first
    assert first.bounding_box()['y'] >= y + button.bounding_box()['height'] - 1
    feed.evaluate('e=>e.scrollTop=80')
    page.wait_for_timeout(200)
    assert abs(button.bounding_box()['y']-y)<1
    feed.evaluate('e=>e.scrollTop=e.scrollHeight')
    page.mouse.move(1,1)
    page.wait_for_timeout(350)
    page.screenshot(path=SHOTS/f'capsule-{width}-{int(dark)}.png',animations='disabled')
    for i in (0,6):
        if width<500: button.tap()
        else: button.press('Enter')
        expect(page.locator(f'.pc-chm-flash[data-mid="msg{i}"]')).to_be_in_viewport()
        if not i: expect(button).to_have_text('1 новая реакция')
    expect(button).to_be_hidden()
    page.evaluate('async()=>{_реакции=null;await загрузитьРеакции(_чат.код)}')
    expect(button).to_be_hidden()
    chat.вкладка(page,'c')
    page.evaluate("""async()=>{reactionFixture.rows.push({message_id:'msg5',user_id:'u-коллега',reaction:'like',earlier:['check']});await загрузитьРеакции(_чат.код)}""")
    chat.вкладка(page,'m')
    expect(button).to_have_text('2 новые реакции')
    button.click()
    expect(button).to_be_hidden()
    print(width,dark,'OK')


def main():
    server, port = chip.сервер()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=chip.хром(), args=["--no-sandbox"])
            for width, dark in [(390,True), (1440,False), (320,False), (320,True), (390,False), (1440,True)]:
                page = browser.new_page(viewport={"width":width, "height":844 if width < 500 else 950},
                                        device_scale_factor=2, service_workers="block", has_touch=width < 500)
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
