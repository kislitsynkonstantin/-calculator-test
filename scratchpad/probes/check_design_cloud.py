"""Local PostgreSQL + Chromium. Separate browser contexts have no shared browser storage."""
import subprocess
import os
from pathlib import Path
from check_design_publish import fixture, serve, sync_playwright


def check(browser, db, shot, route):
    errors = []
    def device(role='manager'):
        p = browser.new_page(viewport={'width':390,'height':844}, locale='ru-RU', device_scale_factor=2, has_touch=True)
        p.on('pageerror', lambda e: errors.append(e.stack[:240]))
        fixture(db, p, role, route)
        p.evaluate("applyThemeMode('light',false);switchTech('design',{вЖурнал:true})")
        p.wait_for_selector('#dpArea')
        assert p.evaluate('DesignCloud.sync()')
        p.evaluate('''() => {
            window.designWrites=[];
            const store=Storage.prototype.setItem;
            Storage.prototype.setItem=function(k,v){
                if(k.startsWith('bmsk.design.'))designWrites.push(k);
                return store.call(this,k,v);
            };
        }''')
        p.set_default_timeout(12000)
        return p

    p = device()
    p.fill('#dpArea','55')
    p.evaluate('dpTechnology.click()')
    p.evaluate('dpTechnology1.click()')
    p.fill('[data-stage=structure]', '15')
    key = p.evaluate("designStore('Баня · 55 м² · Каркас · Рабочий проект',designSnapshot(),null,true)")
    assert key and p.evaluate('DesignCloud.sync()')
    p.evaluate("document.fonts.ready")
    p.click('#presetChip .pc-body')
    card=p.locator('#presetChipCard')
    assert card.locator('.pc-all').evaluate('b=>{const el=document.createElement("div");el.innerHTML=кнопкаВсехПресетов();return b.isEqualNode(el.firstChild)}')
    assert card.locator('.pc-all svg').count()==1
    assert 'Сохранён' in card.inner_text() and 'браузере' not in card.inner_text()
    shot(p,'saved')
    card.locator('.pc-all').click()
    p.wait_for_selector('#presetList .pcard-active')
    assert p.locator('#presetList .pcard-active .pst:not(.loc)').count()==1
    shot(p,'list')
    p.evaluate('closePresetPanel()')
    p.fill('#dpRate','2550')
    p.fill('#clientName','Учебный заказчик')
    p.fill('#contractNumber','12345678')
    p.fill('#contractDate','2026-12-31')
    p.evaluate("""() => {
        cdPhone.value='+7 000 000 00 00';
        cdPassport.value='0000 123456';
        cdPlotAddress.value='Учебный участок';
        onContractDataInput();
        designSyncPlan([40,35,25]);
        _ордер.номер='817';
        invoiceState.byContract[1]={number:'001/1'};
        пометитьПресетГрязным();
    }""")
    p.wait_for_function('!_presetDirty && !DesignCloud.pending(DesignShare.current())')
    snapshot = p.evaluate('designRecords()[activePresetId]')
    assert snapshot['state']['totalNum']==140250
    assert snapshot['state']['contractData']['cdPlotAddress']=='Учебный участок'
    assert p.evaluate('!Object.keys(localStorage).some(k=>k.startsWith("bmsk.design.queue."))')
    assert p.evaluate('designWrites')==[], p.evaluate('designWrites')
    q = device()
    assert q.evaluate('id=>designRecords()[id]',key)==snapshot
    q.evaluate('id=>loadPreset(id)',key)
    assert q.evaluate('designPrice()===140250 && designPlanBalanced() && ppState[1].amounts[0]===56100')
    assert q.evaluate("cdPassport.value==='0000 123456' && _ордер.номер==='817' && invoiceState.byContract[1].number==='001/1'")
    assert q.input_value('[data-stage=structure]')=='15'
    other = device('specialist')
    assert other.evaluate('!Object.keys(designRecords()).length && !DesignShare.list().length')
    other.close()
    print('PASS save, private access, automatic edits, second device, payments and contract', flush=True)

    q.evaluate("""() => {
        window.onlineRpc=_sb.rpc;
        _sb.rpc=(method,args)=>method==='save_design_private'?Promise.resolve({error:{code:'42501'}}):onlineRpc(method,args);
    }""")
    q.fill('#dpArea','60')
    q.evaluate('DesignCloud.flush()')
    assert not q.evaluate('DesignCloud.sync()')
    assert q.evaluate('designWrites')==[]
    assert q.evaluate('DesignCloud.status(DesignShare.current())').startswith('Не удалось')
    q.evaluate('''() => {
        _sb.rpc=(method,args)=>method==='save_design_private'
          ?Promise.resolve({error:{code:'',message:'TypeError: Failed to fetch'}}):onlineRpc(method,args);
    }''')
    assert not q.evaluate('DesignCloud.sync(false)')
    assert q.evaluate("designWrites.some(k=>k.startsWith('bmsk.design.queue.'))")
    q.click('#presetChip .pc-body')
    assert 'в этом браузере' in q.inner_text('#presetChipCard')
    shot(q,'pending')
    q.evaluate("закрытьКарточкуЗначка();DesignCloud.clear();_sb.rpc=onlineRpc;window.dispatchEvent(new Event('online'))")
    q.wait_for_function('!DesignCloud.pending(DesignShare.current())')
    assert p.evaluate('DesignCloud.sync()')
    assert p.input_value('#dpArea')=='60'
    assert q.evaluate('!Object.keys(localStorage).some(k=>k.startsWith("bmsk.design.queue."))')
    q.context.set_offline(True)
    q.fill('#dpArea','59')
    q.evaluate('DesignCloud.flush()')
    assert q.evaluate('Object.keys(localStorage).some(k=>k.startsWith("bmsk.design.queue."))')
    q.context.set_offline(False)
    q.wait_for_function('!DesignCloud.pending(DesignShare.current())')
    assert q.evaluate('!Object.keys(localStorage).some(k=>k.startsWith("bmsk.design.queue."))')
    assert p.evaluate('DesignCloud.sync()')
    assert p.input_value('#dpArea')=='59'
    print('PASS offline queue and reconnect',flush=True)
    p.fill('#dpArea','61')
    p.evaluate('DesignCloud.flush()')
    assert p.evaluate('DesignCloud.sync()')
    q.fill('#dpArea','62')
    q.evaluate('DesignCloud.flush()')
    assert q.evaluate('DesignCloud.sync()')
    assert q.evaluate('Object.values(designRecords()).map(p=>p.state.design.area).sort()')==['61','62']
    assert p.evaluate('DesignCloud.sync()')
    assert p.evaluate('Object.keys(designRecords()).length')==2
    q.evaluate('id=>designRemove(id)',key)
    assert q.evaluate('DesignCloud.sync()')
    assert p.evaluate('DesignCloud.sync()')
    assert not p.evaluate('id=>!!designRecords()[id]',key)
    q.evaluate('DesignCloud.signOut()')
    assert q.evaluate("!activePresetId && !clientName.value && !cdPassport.value && !_ордер.номер")
    assert not errors, errors
    print('PASS conflicting edits retained and tombstone synced',flush=True)


def run(shot=lambda p,tag:None,route=serve):
    with subprocess.Popen(['node',str(Path(__file__).with_name('check_design_shared.cjs')),'--browser'],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE,text=True) as db:
        try:
            with sync_playwright() as pw:
                b=pw.chromium.launch(executable_path=os.getenv('BM_CHROMIUM','/usr/bin/chromium'))
                check(b,db,shot,route)
                b.close()
        finally:
            db.stdin.close()


if __name__=='__main__':
    run()
