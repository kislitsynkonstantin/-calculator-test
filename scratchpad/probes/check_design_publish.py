"""Локальная проверка двух сотрудников в Chromium с PostgreSQL через PGlite.
NODE_PATH=<путь к node_modules> python3 scratchpad/probes/check_design_publish.py
"""
import json
import os
import subprocess
from pathlib import Path

from check_design_flow import ЗАГЛУШКА, ТАБЛИЦЫ_JS, ORIGIN, serve, sync_playwright

BRIDGE = """role=>{
  _sbUser = {..._sbUser, id:'00000000-0000-0000-0000-00000000000'+({manager:1,admin:2,specialist:3})[role]};
  Object.assign(window._sbProfile,{role,is_active:true});
  const from=_sb.from.bind(_sb), rpc=_sb.rpc.bind(_sb);
  _sb.from=table=>{
    if(table==='design_private_presets')return {select(){return this},eq(){return this},order(){return this},
      range(start,end){return db(role,'privateList',{start,end})}};
    if(table==='design_shared_cards')return {select(){return this},order(){return this},
      range(){return db(role,'cards',{})}};
    if(table!=='design_shared_presets') return from(table);
    const query={select(cols=''){this.chat=cols.includes('design_preset_messages');return this},eq(k,v){if(k==='id')this.id=v;return this},
      range(start,end){this.count=end-start+1;this.offset=start;return this},order(){return this.chat?this:db(role,'select',{})}, async maybeSingle(){
        if(this.chat)return db(role,'chat',{id:this.id,limit:this.count,offset:this.offset});
        const {data,error}=await db(role,'select',{});
        return {data:data?.find(r=>r.id===this.id),error};
      }};
    return query;
  };
  _sb.rpc=(method,args)=>['design_journal','design_journal_action','save_design_private','publish_design_preset','change_design_preset','send_design_message'].includes(method)
    ?db(role,method,args):rpc(method,args);
  applyUiStyle('blank',false);
}"""

SAMPLE = """()=>{
  const sample={clientName:'Примеров Алексей Ильич',contractNumber:'00000001', contractDate:'2026-12-30',
    cdPhone:'+7 000 000 00 00',cdEmail:'client@example.org',cdBirthDate:'1991-01-01',cdRegAddress:'Учебный адрес',
    cdPassport:'0000 123456',cdPassportDate:'2021-01-01',cdPassportIssuer:'Учебный отдел',
    cdPassportCode:'000-001',cdPlotAddress:'Учебный участок',cdCadastral:'00:00:0000000:01'};
  for(const [k,v] of Object.entries(sample))document.getElementById(k).value=v;
  updateContractDataStatus();
  const snap=designSnapshot();
  for(const [key] of designRequiredFields()){
    const s=structuredClone(snap);
    (key in s ? s : s.contractData)[key]=' ';
    if(designReady(s))throw Error(key);
  }
  if(!designReady(snap))throw Error('contract');
  designStore('Баня 64 м² · Истра',snap,activePresetId,true);
}"""

def fixture(database, page, role, route=serve):
    def call(*args):
        database.stdin.write(json.dumps(args)+'\n')
        database.stdin.flush()
        result=json.loads(database.stdout.readline())
        if result.get('error'):
            print(result['error'])
        return result
    page.route('**/*',route)
    page.expose_function('db',call)
    page.add_init_script(ЗАГЛУШКА+'\n'+ТАБЛИЦЫ_JS)
    page.set_default_timeout(45000)
    page.goto(ORIGIN,timeout=120000)
    page.wait_for_function('!!window._sbProfile && !!_sbUser')
    page.wait_for_timeout(700)
    page.evaluate(BRIDGE,role)

def flow(browser,database,shot=lambda p,name:None,route=serve):
    errors=[]
    def new(role):
        p=browser.new_page(viewport={'width':390,'height':844}, locale='ru-RU',device_scale_factor=2,has_touch=True)
        p.on('pageerror',lambda e:(errors.append(str(e)),print(e.stack[:350])))
        fixture(database,p,role,route)
        return p
    p=new('manager')
    p.evaluate("switchTech('design',{вЖурнал:true})")
    p.wait_for_selector('#dpArea')
    p.evaluate("designStore('Баня 64 м² · Истра',designSnapshot(),null,true)")
    chip='#presetChip .pc-body'
    p.click(chip)
    assert p.is_visible('[data-act=design-publish]') and not p.is_visible('[data-act=design-sign]')
    shot(p,'draft')
    p.click('#pcTab-c')
    assert 'заказчика' in p.inner_text('#presetChipCard .pc-pane')
    shot(p,'missing')
    p.click('#pcTab-l')
    p.wait_for_selector('#designJournal .pc-lg-w')
    assert 'Пресет создан' in p.inner_text('#designJournal')
    shot(p,'journal')
    p.click('#pcTab-p')
    p.click('#presetChipCard [data-act=close]')
    p.evaluate('открытьДоску()')
    assert not p.locator('.design-board-card').count()
    p.evaluate('закрытьДоску()')
    p.evaluate(SAMPLE)
    p.click(chip)
    assert p.is_visible('[data-act=design-sign]')
    assert 'Проектирование' in p.text_content('#presetChipCard .pc-kind')
    shot(p,'ready')
    p.focus('#pcTab-p')
    p.keyboard.press('ArrowLeft')
    assert p.is_visible('#pcTab-chat[aria-selected=true]') and not p.is_visible('#designChat textarea')
    p.click('#pcTab-p')
    p.click('#pcTab-chat')
    shot(p,'private')
    p.click('[data-act=design-publish]')
    p.click('#confirmDialogCancel')
    assert not p.evaluate('DesignShare.current().publication')
    if not p.locator('#presetChipCard.show').count(): p.click(chip)
    p.click('#pcTab-p')
    p.click('[data-act=design-publish]')
    shot(p,'publish')
    p.click('#confirmDialogOk')
    p.wait_for_function('DesignShare.current()?.publication?.revision===1')
    p.wait_for_timeout(400)
    if not p.locator('#presetChipCard.show').count(): p.click(chip)
    p.wait_for_selector('#presetChipCard.show')
    shot(p,'published')
    field='#designChat textarea'
    bubble='#designChat .pc-chx'
    p.click('#pcTab-chat')
    p.wait_for_selector('#designChat .pc-ch-empty')
    shot(p,'empty')
    p.fill(field,'Уточнили размеры террасы?')
    p.press(field,'Enter')
    p.wait_for_selector(bubble)
    assert p.inner_text(bubble)=='Уточнили размеры террасы?'
    p.fill(field,'Черновик')
    p.click('#pcTab-l')
    p.click('#pcTab-chat')
    assert p.input_value(field)=='Черновик'
    p.fill(field,'')
    p.evaluate('закрытьКарточкуЗначка();открытьДоску()')
    p.wait_for_selector('#designBoard .design-board-card')
    assert p.locator('.design-board-card').count()==1
    shot(p,'board')
    p.evaluate('закрытьДоску()')
    p.click(chip)
    p.click('#pcTab-chat')
    p.wait_for_selector(bubble)
    q=new('specialist')
    q.evaluate("openPresetPanel();switchPresetTab('shared')")
    shared='#sharedPresetList .shared-pcard:has-text("Истра")'
    q.wait_for_selector(shared)
    assert q.evaluate("DesignShare.list().length===1 && !DesignShare.list()[0].state.contractData")
    assert q.evaluate('DesignShare.list()[0].state.totalNum') == 160000
    shot(q,'shared')
    q.click(shared+' .btn-shared-use')
    q.wait_for_function("DesignShare.current()?.remote && currentTech==='design'")
    assert q.evaluate("designPrice()===160000 && !activePresetId && !Object.keys(designRecords()).length")
    q.click(chip)
    assert not q.is_visible('[data-act=design-sign]') and not q.is_visible('[data-act=design-publish]')
    shot(q,'opened')
    q.click('#pcTab-chat')
    q.wait_for_selector(bubble)
    assert q.inner_text(bubble)=='Уточнили размеры террасы?'
    q.fill(field,'Да, 3 × 6 м. Обновлю план первого этажа.')
    q.click('#designChat .pc-chsend')
    q.wait_for_function("document.querySelectorAll('#designChat .pc-chx').length===2")
    # Другая учётная запись получает ответ без переоткрытия вкладки.
    p.wait_for_function("document.querySelectorAll('#designChat .pc-chx').length===2")
    assert p.locator(bubble).last.inner_text()==q.locator(bubble).last.inner_text()
    p.evaluate('закрытьКарточкуЗначка();открытьДоску()')
    shot(q,'conversation')
    q.evaluate("applyThemeMode('dark',false)")
    shot(q,'dark')
    q.fill(field,'<b>Проверка</b>')
    q.evaluate("""()=>{
      const send=_sb.rpc;
      _sb.rpc=async (...args)=>{
        await send(...args);
        _sb.rpc=send;
        throw new Error('lost response');
      };
    }""")
    q.press(field,'Enter')
    q.wait_for_selector('#designChat [role=status]:not(:empty)')
    assert q.input_value(field)=='<b>Проверка</b>'
    q.click('#designChat .pc-chsend')
    q.wait_for_function("!document.querySelector('#designChat textarea').value")
    assert not q.locator(bubble+' b').count()
    q.click('#presetChipCard [data-act=close]')
    q.click('#btnContractData')
    assert q.evaluate("cdPassport.readOnly && cdPassportIssuer.readOnly && dcClient.readOnly && designNum.readOnly")
    assert not q.is_visible('#cdPassportBtn') and not q.is_visible('#dcActions')
    assert not q.is_visible('#contractDataOverlay button[onclick^="confirmClearContractData"]')
    shot(q,'details')
    q.evaluate('closeContractDataModal()')
    q.click(chip)
    q.click('[data-act=design-board]')
    q.wait_for_selector('.design-board-card')
    assert not q.locator('.design-board-card .dsk-foot button').count()
    assert q.evaluate("()=>{DesignShare.clear(); return !cdPassport.value && !clientName.value && !cdPassport.readOnly}")
    q.close()
    p.click('.design-board-card .dsk-foot button')
    shot(p,'sign')
    p.click('#confirmDialogCancel')
    assert not p.evaluate("DesignShare.current().signedAt")
    p.click('.design-board-card .dsk-foot button')
    p.click('#confirmDialogOk')
    p.wait_for_function("DesignShare.current()?.signedAt && designBoardStage==='active'")
    shot(p,'active')
    p.click('.design-board-card .dsk-foot button')
    p.wait_for_function("designBoardStage==='done'")
    shot(p,'done')
    p.click('.design-load')
    p.click(chip)
    assert p.evaluate("designRecords()[activePresetId].signedAt && dpRate.inert && cdPassport.readOnly")
    shot(p,'signed')
    p.evaluate("applyThemeMode('dark',false)")
    shot(p,'night')
    p.click('#pcTab-chat')
    p.wait_for_function("document.querySelectorAll('#designChat .pc-chx').length===3")
    assert p.locator(bubble).last.text_content()=='<b>Проверка</b>'
    p.fill(field,'Получил обновлённый план.')
    p.press(field,'Enter')
    p.wait_for_function("document.querySelectorAll('#designChat .pc-chx').length===4")
    # Данные создаются только в изолированной тестовой базе PGlite.
    p.click('#pcTab-p')
    p.evaluate('''async ()=>{
      for(let i=1;i<=49;i++){
        const {error}=await _sb.rpc('send_design_message',{
          p_design_id:DesignShare.current().publication.id,p_id:новыйИдЧата(),p_body:'Этап '+i
        });
        if(error)throw Error(error.message);
      }
    }''')
    p.click('#pcTab-chat')
    p.wait_for_function("document.querySelectorAll('#designChat .pc-chx').length===50")
    p.click('#designChat .pc-ch-retry')
    p.wait_for_function("document.querySelectorAll('#designChat .pc-chx').length===53")
    assert p.locator(bubble).first.inner_text()=='Уточнили размеры террасы?'
    assert p.locator(bubble).last.inner_text()=='Этап 49'
    assert not p.locator('#designChat .pc-ch-retry').count()
    p.click('#presetChipCard [data-act=close]')
    p.evaluate('открытьДоску()')
    p.click('#designBoard .dsk-col.cur .design-board-card .dsk-foot button')
    p.wait_for_function("designBoardStage==='active'")
    assert p.evaluate("DesignShare.current().signedAt && DesignShare.current().designStage==='active'")
    p.evaluate("закрытьДоску(); designReset({project:false})")
    assert p.evaluate("dpRate.inert && cdPassport.readOnly")
    p.evaluate("designReset({})")
    assert p.evaluate("!dpRate.inert && !cdPassport.readOnly && !cdPassport.value")
    assert not errors,errors
    print('OK Design draft, readiness, publication, specialist view, chat, retry, signing, board and completion')

def run(shot=lambda p,name:None,route=serve):
    with subprocess.Popen(['node',str(Path(__file__).with_name('check_design_shared.cjs')),'--browser'],
                          text=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as sql:
        try:
            with sync_playwright() as pw:
                browser=pw.chromium.launch(executable_path=os.getenv('BM_CHROMIUM','/usr/bin/chromium'))
                flow(browser,sql,shot,route)
                browser.close()
        finally:
            sql.stdin.close()

if __name__=='__main__':
    run()
