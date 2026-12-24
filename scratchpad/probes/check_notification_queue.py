"""Offline notification smoke test. Load the real app with the fixture Supabase client."""
from playwright.sync_api import sync_playwright
import check_preset_chip as fixture
from check_capture_fonts import load_fonts, verify_fonts
from pathlib import Path
import os

def run(browser, url):
    page = browser.new_page(service_workers='block')
    page.set_default_timeout(8000)
    errors = []
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.route('**/*',lambda r: r.continue_() if r.request.url.startswith(url) else r.abort())
    load_fonts(page)
    page.add_init_script(fixture.ЗАГЛУШКА + '\n' + fixture.ТАБЛИЦЫ_JS)
    page.goto(url + 'index.html')
    page.wait_for_function('window._pricingLoaded && window._sbProfile')
    page.evaluate('''() => {
      selectProjectOption(0);
      window.testQueue = () => {
        уведомленияСверху.clear();
        window.visits=[];
        showToast('Пресет сохранён');
        for(const [key,kind,title,text,action] of [
          ['ap:1','ok','Расчёт согласован','Озёрный · 7 × 8 м','Открыть расчёт'],
          ['chat:1','chat','Непрочитанное в чате пресета','Сосны · 3 сообщения больше часа','Открыть чат'],
          ['ap:2','back','Расчёт вернули с правками','Сосны · 8 × 9 м','Открыть правки']
        ]) for(let i=0;i<2;i++) показатьВсплывашку({ключ:key,вид:kind,заголовок:title,текст:text,кнопка:action,действие:()=>visits.push(key)});
        showToast('Не удалось сохранить пресет: нет связи', 20000);
      };
    }''')
    page.wait_for_timeout(1200)
    pop = page.locator('#ntPop')
    dialog = page.locator('#ntOthers')
    for w,h in [(390,844),(320,640),(844,390),(1440,900)]:
        for dark in [True,False]:
            page.set_viewport_size({'width':w,'height':h})
            msg = ("Заблокировано:\n• Пластиковые окна Rehau профиль Intelio 80 (с фурнитурой Roto, Reze или аналоги)"
                   "\n• Пластиковые окна Rehau профиль Blitz 60 (с фурнитурой Roto, Reze или аналоги)")
            page.evaluate("""([dark,msg])=>{document.body.classList.toggle('dark',dark);
              уведомленияСверху.clear();showToast(msg,60000)}""",[dark,msg])
            def check_list(panel):
                title=panel.locator('.nt-pop-h')
                lines=panel.locator('.nt-pop-lines')
                assert title.inner_text()=='Заблокировано:'
                assert lines.text_content()==msg.split('\n',1)[1]
                assert title.evaluate('e=>getComputedStyle(e).fontWeight')=='600'
                assert lines.evaluate('e=>getComputedStyle(e).fontWeight==="400" && e.scrollWidth<=e.clientWidth+1')
            check_list(pop)
            if w==390:
                verify_fonts(page,pop.locator('.nt-pop-lines'))
                page.screenshot(path=str(Path(os.getenv('BM_SHOTS','/tmp'))/f'blocked19-{dark}.png'))
            page.evaluate("showToast('Ошибка сохранения',60000)")
            pop.locator('.nt-more').click()
            check_list(dialog)
            page.keyboard.press('Escape')
            page.evaluate('night=>{document.body.classList.toggle("dark",night);testQueue()}',dark)
            assert pop.locator('.nt-pop-i').count()==1
            assert pop.locator('.nt-more').inner_text()=='Ещё 4'
            assert 'нет связи' in pop.inner_text()
            start = pop.bounding_box()
            if w==390 and dark:
                page.screenshot(path=str(Path(os.getenv('BM_SHOTS','/tmp'))/'queue-top.png'))
            pop.locator('.nt-more').click()
            dialog.wait_for(state="visible")
            page.wait_for_function("!document.querySelector('#ntOthers').getAnimations().length")
            box = dialog.bounding_box()
            assert pop.bounding_box()==start
            assert abs(box['x']-start['x'])<1 and box['width']==start['width']
            assert abs(box['y']-start['y']-start['height'])<1
            assert box['y']+box['height']<=h and w-start['x']-start['width']<=18
            assert not page.locator(':modal').count()
            assert pop.locator('.nt-more').get_attribute('aria-expanded')=='true'
            if h==390:
                assert dialog.evaluate('e=>e.scrollHeight>e.clientHeight')
            assert dialog.locator('.nt-pop-h').all_text_contents()==['Расчёт вернули с правками','Непрочитанное в чате пресета','Расчёт согласован','Пресет сохранён']
            assert page.evaluate("""() => [...document.querySelectorAll('#ntOthers,#ntPop,.nt-pop-i,.nt-actions')].every(e=>e.scrollWidth<=e.clientWidth+1 && e.getBoundingClientRect().right<=innerWidth+1)""")
            if w==390 or w==1440:
                page.screenshot(path=str(Path(os.getenv('BM_SHOTS','/tmp'))/f'queue-{w}-{dark}.png'))
            page.keyboard.press('Escape')
            assert not dialog.is_visible()
            pop.locator('.nt-more').click()
            dialog.locator('[data-k="chat:1"] .nt-pop-go').click()
            assert page.evaluate('visits')==['chat:1']
            pop.locator('.nt-pop-x').click()
            assert 'вернули' in pop.inner_text()
            pop.locator('.nt-pop-go').click()
            assert page.evaluate('visits')==['chat:1','ap:2']
            print('PASS',w,dark,flush=True)
    pop.locator('.nt-more').click()
    dialog.locator('.nt-pop-x').first.click()
    assert not dialog.is_visible() and not pop.locator('.nt-more').count()
    page.evaluate('testQueue()')
    pop.locator('.nt-more').click()
    dialog.locator('.nt-pop-x').first.click()
    dialog.wait_for(state="visible")
    assert dialog.locator('.nt-pop-i').count()==3
    pop.locator('.nt-more').click()
    assert not dialog.is_visible()
    pop.locator('.nt-more').click()
    page.mouse.click(2,2)
    assert not dialog.is_visible()
    page.evaluate('testQueue()')
    pop.locator('.nt-pop-x').click()
    pop.locator(".nt-more").click()
    page.evaluate("showToast('Ошибка соединения')")
    assert "Ошибка соединения" in dialog.inner_text()
    page.keyboard.press("Escape")
    pop.get_by_text("Ошибка соединения").wait_for()
    page.evaluate("""() => {уведомленияСверху.clear(); тостДоски('Карточка перемещена',()=>visits.push('undo'));}""")
    pop.locator('.nt-pop-go').click()
    assert page.evaluate('visits.at(-1)')=='undo'
    page.evaluate("""() => {
      const key=SECTIONS[0].key, list=document.getElementById('list_'+key);
      const option={id:997700,name:'Водосток',price:65000,checked:true};
      getCustomOpts(key).push(option);
      list.append(buildCustomOptItem(key,option));calc();window.beforeDelete=al2ИтогДо();
      window.removeDemo=()=>deleteCustomOpt(key,option.id,new Event('click'));
      removeDemo();
    }""")
    assert not page.locator('#lbl_custom_997700').count()
    pop.locator('.nt-pop-go').click()
    assert page.locator('#lbl_custom_997700').count()==1
    assert page.evaluate('beforeDelete===al2ИтогДо()')
    page.evaluate("""() => {уведомленияСверху.clear();removeDemo();window.original=selectedProject;selectedProject=null;}""")
    pop.locator('.nt-pop-go').click()
    assert not page.locator('#lbl_custom_997700').count()
    page.evaluate("""() => {selectedProject=window.original;уведомленияСверху.clear();showToast('a'.repeat(350)+'<b>demo</b>',300)}""")
    assert not pop.locator('b').count()
    page.wait_for_function("!document.querySelector('#ntPop .nt-pop-i')")
    assert not errors,errors
    print('PASS actions, undo, context, timer, escaping')
    page.close()

if __name__=='__main__':
    server,port=fixture.сервер()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=fixture.хром())
            run(browser,f'http://127.0.0.1:{port}/')
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
