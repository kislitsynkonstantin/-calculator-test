"""Сохранение имени чужого общего пресета под замком на телефоне и десктопе."""
from check_locked_details import SETUP, сервер, хром, ЗАГЛУШКА, ТАБЛИЦЫ_JS, sync_playwright

def run(browser, url, width):
    p = browser.new_page(viewport={'width': width, 'height': 900}, has_touch=width < 700)
    p.route('**/*', lambda r: r.continue_() if r.request.url.startswith(url) else r.abort())
    p.add_init_script(ЗАГЛУШКА + '\n' + ТАБЛИЦЫ_JS)
    p.goto(url)
    p.set_default_timeout(4000)
    p.wait_for_function('window._sbProfile && !!_sbUser')
    p.evaluate('()=>selectProjectOption(0)')
    p.wait_for_timeout(450)
    p.evaluate(SETUP, False)
    p.wait_for_timeout(950)
    p.evaluate("""()=>{
      _sbProfile.role='admin';
      const row=window.__ТАБЛИЦЫ.preset_links[0];
      row.locked=_sharedPresets[0].locked=true;
      window.calls=[];
      window.__RPC.preset_board=()=>[
        {code:row.short_code,preset_name:'До правки',state:'approved',approved_total:3200000,
         approved_at:new Date().toISOString(),author_name:'Анна Лесная',tech:'frame',thickness:'150 мм',project_name:'Сосна'},
        {code:'847263',preset_name:'Вторая карточка',state:'pending',sent_total:4200000}
      ];
      window.__RPC.preset_board_clients=()=>[{code:row.short_code,client_short:'Иванов А.'}];
      window.__RPC.rename_shared_preset=arg=>{
        calls.push(arg.p_title);
        if(arg.p_previous!==row.name || arg.p_code!==row.short_code) throw Error('stale');
        return row.name='#60218495 '+arg.p_title;
      };
      переключитьКарточкуЗначка();
    }""")
    p.wait_for_timeout(350)
    p.evaluate("()=>загрузитьДоску(true)")
    def edit():
        if width<700:
            p.tap('.rename-title')
            p.tap('.rename-title')
        else:
            p.dblclick('.rename-title')
    field='.rename-shared input'
    edit()
    p.fill(field,'Новый проект')
    p.click('#presetChipCard .pc-k')
    p.wait_for_timeout(350)
    assert p.evaluate('calls')==['Новый проект'], 'Имя потеряно при касании вне поля'
    assert p.inner_text('.rename-title')=='#60218495 Новый проект'
    assert p.evaluate("строкаДоски('314159').preset_name")=='#60218495 Новый проект'
    edit()
    p.fill(field,'Отмена')
    p.press(field,'Escape')
    assert p.evaluate('calls')==['Новый проект']
    edit()
    p.fill(field,'Проект 2')
    p.press(field,'Enter')
    p.wait_for_selector('.rename-title')
    p.evaluate("()=>{закрытьКарточкуЗначка();openPresetPanel();switchPresetTab('shared')}")
    p.wait_for_timeout(650)
    p.click('.rename-pencil')
    assert p.input_value(field)=='Проект 2'
    p.fill(field,'Проект 3')
    (p.tap if width<700 else p.click)('.rename-shared button svg')
    p.wait_for_selector('.rename-shared',state='detached')
    p.evaluate('()=>loadSharedPresets()')
    assert 'Проект 3' in p.inner_text('#sharedPresetList .shared-pcard-name')
    assert p.evaluate('calls')==['Новый проект','Проект 2','Проект 3']
    p.click('.rename-pencil')
    p.fill(field,'Проект 4')
    p.locator(field).blur()
    p.wait_for_selector('.rename-shared',state='detached')
    assert p.evaluate('calls')==['Новый проект','Проект 2','Проект 3','Проект 4']
    p.evaluate("()=>{window.__RPC.rename_shared_preset=()=>null}")
    p.click('.rename-pencil')
    p.fill(field,'Не записано')
    p.click('.rename-shared button')
    p.wait_for_selector('.rename-shared small:not(:empty)')
    assert p.input_value(field)=='Не записано'
    p.press(field,'Escape')
    assert 'Проект 4' in p.inner_text('#sharedPresetList .shared-pcard-name')
    assert p.evaluate("строкаДоски('314159').preset_name")=='#60218495 Проект 4'
    p.evaluate('''()=>{closePresetPanel();_доска.строки=[]; _sharedPresets=[];
      document.body.classList.add('dark','ui-blank');document.documentElement.dataset.tone='bmsk';
      appSettings.boardWho='all';_доска.вид='agreed';открытьДоску()}''')
    p.wait_for_function('!_доска.грузится')
    card=p.locator('[data-dsk-col="agreed"] [data-dsk-code="314159"]')
    assert card.locator('.dsk-nm2').inner_text()=='#60218495 Проект 4'
    assert card.locator('.dsk-cl').inner_text()=='Иванов А.'
    assert p.evaluate('''()=>{const row=строкаДоски('314159');return доскаВидна(row,'проект 4')
      && доскаВидна(row,'60218495') && !доскаВидна(row,'до правки')
      && строкаДоски('847263').preset_name==='Вторая карточка'
      && доскаСумма(row)===3200000 && __RPC.preset_board()[0].preset_name==='До правки'}''')
    p.wait_for_timeout(400)
    p.close()
    print(width,'OK',flush=True)

if __name__=='__main__':
    server,port=сервер()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=хром(),args=['--no-sandbox'])
            for width in (390,1440):
                run(browser,f'http://127.0.0.1:{port}/',width)
    finally:
        server.shutdown()
