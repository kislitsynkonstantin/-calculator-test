"""Stale shared preset versus saved price. Local fixtures only. Run from project root."""
from playwright.sync_api import sync_playwright
from check_capture_fonts import load_fonts
import check_shared_lock_btn as fixture
import os

with sync_playwright() as pw:
    for engine, width in [(pw.chromium,390),(pw.webkit,390),(pw.chromium,1440)]:
        browser = engine.launch(executable_path='/usr/bin/chromium' if engine == pw.chromium else engine.executable_path)
        p = browser.new_page(viewport=dict(width=width,height=844),is_mobile=width<500,has_touch=width<500,service_workers='block')
        p.set_default_timeout(30000)
        url = 'https://test.calculator.baniamsk.ru/'
        p.route('**/*',lambda r:r.fulfill(path='index.html') if r.request.url==url else r.abort())
        load_fonts(p)
        p.add_init_script(fixture.ЗАГЛУШКА+'\n'+fixture.ТАБЛИЦЫ_JS)
        p.on('pageerror',lambda e: print(str(e)[:150]))
        p.goto(url)
        p.wait_for_function('!!window._sbProfile && !!_sbUser')
        p.evaluate("""async()=>{
          window._sbProfile.role='manager';
          const project=PROJECTS[0], code='123456';
          const state={version:1,tech:'frame',project:{name:project[0],data:[...project]},thickness:1,
            checkedOptions:{},customOptions:{engineering:[{id:1005,name:'Инженерные работы',checked:true,price:1490000}]}};
          const saved={short_code:code,author_id:'other',is_public:true,locked:false,state,name:'Проба'};
          window.__ТАБЛИЦЫ.preset_links=[saved];
          const cache=structuredClone(saved);
          cache.state.customOptions.engineering[0].price+=154380;
          _sharedPresets.push(cache);
          window.calls=[];
          window.__RPC.preset_approval_print=a=>{calls.push(a);return null};
          if (!await openSharedPresetByCode(code)) throw Error('open failed');
          window.original=отпечатокСостава(составДляСогласования());
          const a={code,state:'approved',approved_print:original,current_print:original};
          window.__ТАБЛИЦЫ.preset_approvals=[a];
          _доска.строки = [{...a}];
          _согласование={код:code,строка:a,когда:Date.now()};
          отрисоватьЗначокПресета();
        }""")
        p.wait_for_timeout(4500)
        assert p.evaluate("getCustomOpts('engineering')[0].price") == 1490000
        assert p.evaluate('согласованиеДействует() && !calls.length')
        assert p.evaluate("доскаСтолбец(строкаДоски('123456'))") == 'agreed'
        p.evaluate("""()=>{ getCustomOpts('engineering')[0].price+=100;calc(); }""")
        p.wait_for_function('calls.length===1')
        assert p.evaluate("!согласованиеДействует() && calls[0].p_code==='123456' && calls[0].p_print!==original")
        assert p.evaluate("доскаСтолбец(строкаДоски('123456'))") == 'review'
        p.evaluate("""()=>{getCustomOpts('engineering')[0].price-=100;calc();}""")
        p.wait_for_function('calls.length===2')
        assert p.evaluate('согласованиеДействует() && calls[1].p_print===original')
        assert p.evaluate("доскаСтолбец(строкаДоски('123456'))") == 'agreed'
        # Ошибка записи не должна изменить доску даже при отличающемся составе.
        p.evaluate("""async()=>{
          const from=_sb.from;
          try {
            _sb.from=()=>({update:()=>({eq:()=>({select:()=>({single:async()=>({error:{message:'test'}})})})})});
            getCustomOpts('engineering')[0].price+=200;
            await collabWriteSection('spec');
          } finally { _sb.from=from; }
          отрисоватьЗначокПресета();
        }""")
        p.wait_for_timeout(4200)
        assert p.evaluate("calls.length===2 && доскаСтолбец(строкаДоски('123456'))==='agreed'")
        p.evaluate("""()=>{window.__ТАБЛИЦЫ.preset_links=[];window.__RPC.get_preset_by_code=()=>[]}""")
        assert not p.evaluate("openSharedPresetByCode('123456')")
        # An owner's stale browser copy must not win, even if newer by timestamp.
        p.evaluate("""()=>{
          const id='own', code='654321';
          const make=price=>({version:1,tech:'frame',project:{name:PROJECTS[0][0],data:[...PROJECTS[0]]},
            thickness:1,checkedOptions:{},customOptions:{engineering:[{id:1005,name:'Работы',checked:true,price}]}});
          window.mine={id,shortCode:code,sharedId:code,publishedAs:'public',name:'Проба',state:make(9999999),savedAt:'2099-01-01'};
          window.published={preset_id:id,short_code:code,author_id:_sbUser.id,locked:true,is_public:true,
            state:make(2300000),spec_state:make(1490000),updated_at:'2026-01-01',name:'Проба'};
          window.__ТАБЛИЦЫ.preset_links=[published];
          _sharedPresets.push({...published,spec_state:mine.state});
          saveAllPresets({own:mine});
        }""")
        assert p.evaluate("loadPreset('own')")
        assert p.evaluate("activePresetId==='own' && getCustomOpts('engineering')[0].price===1490000")
        assert not p.evaluate('_вОчередь(mine)')
        p.evaluate("""()=>{
          published.spec_state.customOptions.engineering[0].price=1500000;
          saveAllPresets({own:mine});
        }""")
        p.evaluate("восстановитьОткрытыйПресет()")
        assert p.evaluate("getCustomOpts('engineering')[0].price===1500000")
        p.evaluate("""()=>{
          window.__ТАБЛИЦЫ.preset_links=[];
          saveAllPresets({own:mine});
        }""")
        assert not p.evaluate("loadPreset('own')")
        assert p.evaluate("getCustomOpts('engineering')[0].price===1500000")
        p.evaluate("""()=>{
          published.locked=false;
          published.spec_state.customOptions.engineering[0].price=1510000;
          window.__ТАБЛИЦЫ.preset_links=[published];
        }""")
        assert p.evaluate("loadPreset('own')")
        assert p.evaluate("_activeSharedCode==='654321' && !activePresetId && getCustomOpts('engineering')[0].price===1510000")
        assert p.evaluate("sharePreset('own',true)") == '654321'
        assert p.evaluate("window.__ТАБЛИЦЫ.preset_links[0].state.customOptions.engineering[0].price===2300000")
        assert p.evaluate('''async()=>{
          const old={...mine,publishedAs:null,вОчередиС:'2099-01-01'};
          _записатьОчередь({own:old});
          let writes=0;
          window.__RPC.save_own_preset_link=()=>{writes++;return true};
          await выгрузитьОчередь();
          return !writes && !window.__ТАБЛИЦЫ.presets?.some(x=>x.id==='own');
        }''')
        assert p.evaluate("_вОчередь({id:'draft',state:mine.state})")
        print(engine.name,width,'PASS',flush=True)
        browser.close()
