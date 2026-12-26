"""Local preset board fixture. Run from project root."""
from playwright.sync_api import sync_playwright
from check_capture_fonts import load_fonts
import check_shared_lock_btn as fixture
import os

with sync_playwright() as pw:
    for engine, width in [(pw.chromium,390),(pw.webkit,390),(pw.chromium,768),(pw.chromium,1440)]:
        browser = engine.launch(executable_path='/usr/bin/chromium' if engine == pw.chromium else engine.executable_path)
        p = browser.new_page(viewport=dict(width=width,height=844),is_mobile=width<500,has_touch=width<500,service_workers='block')
        p.set_default_timeout(6000)
        url = 'https://test.calculator.baniamsk.ru/'
        p.route('**/*',lambda r:r.fulfill(path='index.html') if r.request.url==url else r.abort())
        load_fonts(p)
        p.add_init_script(fixture.ЗАГЛУШКА+'\n'+fixture.ТАБЛИЦЫ_JS)
        p.on('pageerror',lambda e: print(str(e)[:150]))
        p.goto(url)
        p.wait_for_function('!!window._sbProfile && !!_sbUser')
        p.evaluate("""()=>{
          applyUiStyle('blank',false); document.body.classList.remove('dark');
          window.__ТАБЛИЦЫ.profiles.push({id:'m',role:'manager',is_active:true,first_name:'Анна',last_name:'Петрова'},
             {id:'disabled',role:'manager',is_active:false,name:'Нет'});
          window.row={code:'123456',state:'approved',author_id:'a',sent_by:'a',author_name:'Анатолий Иванов',
            preset_name:'Баня «Дортмунд-2» 6,5×11 м',approved_total:10098272,approved_at:'2026-12-25',messages:22,for_all:true};
          window.__RPC.preset_board=()=>[{...row}];
          window.__RPC.preset_board_clients=()=>[{code:row.code,client_short:'Соколов Н. И.'}];
          window.__RPC.admin_reassign_preset_author=args=>{
            window.saved=args;
            return {author_id:'m',author_name:'Анна Петрова'};
          };
          appSettings.boardWho='all'; открытьДоску(); _доска.вид='agreed'; отрисоватьДоску();
        }""")
        btn=p.locator('[data-dsk-author]')
        btn.wait_for()
        p.evaluate('document.fonts.ready')
        p.wait_for_timeout(350)
        path=os.getenv('BM_SHOTS','/tmp')+'/author-'+str(width)
        p.screenshot(path=path+'.png')
        assert btn.bounding_box()["height"] >= 44
        btn.click()
        select=p.locator('#boardAuthorSelect')
        select.select_option('m')
        assert select.locator('option').count()==2
        box=p.locator("#boardAuthorDlg").bounding_box()
        assert abs(box["x"]*2+box["width"]-width)<3 and abs(box["y"]*2+box["height"]-844)<3
        p.screenshot(path=path+'-select.png')
        p.keyboard.press('Escape')
        assert btn.is_visible() and not p.evaluate('!!window.saved')
        assert btn.bounding_box()["height"] >= 44
        btn.click()
        select.select_option('m')
        p.click('#boardAuthorSave')
        p.wait_for_function("document.querySelector('.dsk-foot .who')?.textContent==='Анна Петрова'")
        assert p.evaluate('saved')==dict(p_code='123456',p_expected_author='a',p_manager='m')
        p.evaluate("()=>{window._sbProfile.role='manager';отрисоватьДоску()}")
        assert btn.count()==0
        print(engine.name,width,'OK',flush=True)
        p.evaluate("()=>{_sbUser.id='m';appSettings.boardWho='mine';отрисоватьДоску()}")
        assert p.locator('.dsk-card').count()==1
        p.evaluate("()=>обновитьАвтораНаДоске('123456',{author_id:'other',author_name:'Другой менеджер'})")
        assert p.locator('.dsk-card').count()==0
        p.evaluate("""async()=>{
          закрытьДоску();
          _activeSharedCode='123456';
          _sharedPresets.push({short_code:'123456',name:'Баня «Дортмунд-2»',author_id:'m',author_name:'Анна Петрова',is_public:true});
          window.__RPC.preset_events=()=>[{id:'event1',event_type:'preset_author_changed',
            created_at:new Date().toISOString(),user_id:'admin1',user_name:'Иван Сидоров',
            details:{presetCode:'123456',rows:[{k:'Автор',a:'Анатолий Иванов',b:'Анна Петрова'}]}}];
          отрисоватьЗначокПресета();
          _пкВкладка='l';
          await загрузитьЖурналПресета(true);
          переключитьКарточкуЗначка();
        }""")
        event=p.locator('#presetChipCard [data-evt="preset_author_changed"]')
        event.wait_for()
        assert 'Автор пресета изменён' in event.inner_text()
        assert 'Анатолий Иванов → Анна Петрова' in event.inner_text()
        assert 'Иван' in event.inner_text()
        assert not p.evaluate("видыПравокПресета().includes('preset_author_changed')")
        p.wait_for_timeout(350)
        p.screenshot(path=path+'-journal.png')
        browser.close()
