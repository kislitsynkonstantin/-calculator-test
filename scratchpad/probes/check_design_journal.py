"""Offline Chromium with the calculator's real save path and in-memory PostgreSQL."""
import os
from pathlib import Path
import subprocess
from check_design_publish import fixture, serve, sync_playwright


def check(p, db, shot, route):
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    fixture(db,p,'manager',route)
    p.evaluate("applyThemeMode('light',false);switchTech('design',{вЖурнал:true})")
    p.wait_for_selector('#dpArea')
    p.set_default_timeout(15000)
    assert p.evaluate('DesignCloud.sync()')
    key=p.evaluate("designStore('Баня · 64 м² · Истра',designSnapshot(),null,true)")
    assert key and p.evaluate('DesignCloud.sync(false)')
    p.fill('#dpRate','2800')
    p.evaluate('DesignCloud.flush()')
    assert p.evaluate('DesignCloud.sync(false)')
    p.fill('[data-stage=ar]','15')
    p.evaluate('DesignCloud.flush()')
    assert p.evaluate('DesignCloud.sync(false)')
    p.evaluate("""() => {
        cdEmail.value='sample@example.org';
        cdPassport.value='0000 123456';
        cdPhone.value='+7 000 000 00 00';
        onContractDataInput();
    }""")
    p.wait_for_function('!_presetDirty && !DesignCloud.pending(DesignShare.current())')
    p.click('#presetChip .pc-body')
    p.click('#pcTab-l')
    journal=p.locator('#designJournal')
    journal.locator('.pc-lg-w').first.wait_for()
    text=journal.inner_text()
    assert 'Пресет создан' in text and 'Срок АР' in text and 'Стоимость проекта' in text,text
    shot(p,'journal')
    journal.locator('.pc-lg-chev').first.click()
    text=journal.inner_text()
    assert 'Телефон' in text and 'Электронная почта' in text and 'паспорта' in text,text
    assert not any(v in text for v in ('123456','@example','+7 000')),text
    shot(p,'details')
    print('PASS autosave, price, stage, customer details and redaction',flush=True)
    p.click('#presetChipCard [data-act=close]')
    p.evaluate("""() => {
      window.rpc96=_sb.rpc;
      _sb.rpc=(name,args)=>name==='save_design_private'?Promise.resolve({error:{code:'offline'}}):rpc96(name,args);
    }""")
    for days in ['16','17']:
        p.fill('[data-stage=ar]',days)
        p.evaluate('DesignCloud.flush()')
        assert not p.evaluate('DesignCloud.sync(false)')
    p.evaluate('DesignCloud.clear();_sb.rpc=rpc96')
    assert p.evaluate('DesignCloud.sync()')
    p.evaluate('id=>loadPreset(id)',key)
    p.click('#presetChip .pc-body')
    p.click('#pcTab-l')
    p.wait_for_function('designJournal.innerText.includes("Пресет открыт")')
    assert journal.inner_text().count('Срок АР')==3,journal.inner_text()
    assert p.input_value('[data-stage=ar]')=='17'
    print('PASS multiple offline revisions and reopening',flush=True)
    p.evaluate("""() => {
      _sb.rpc=(name,args)=>name==='design_journal'?Promise.resolve({error:{code:'offline'}}):rpc96(name,args);
    }""")
    journal.locator('[data-act=dj-refresh]').click()
    journal.locator('[role=alert]').wait_for()
    p.evaluate('_sb.rpc=rpc96')
    journal.locator('[data-act=dj-refresh]').click()
    journal.locator('[role=alert]').wait_for(state='detached')
    assert journal.inner_text().count('Срок АР')==3
    assert not errors,errors
    print('PASS read failure and retry',flush=True)
    p.evaluate('''async()=>{
        _sb.rpc=async (method,args)=>{
          const response=await rpc96(method,args);
          return method==='design_journal_action'?{error:{code:'offline'}}:response;
        };
        await DesignJournal.action(DesignShare.current(),'print');
        _sb.rpc=rpc96;
    }''')
    assert p.evaluate('Object.keys(localStorage).some(k=>k.startsWith("bmsk.design.actions."))')
    p.evaluate("window.dispatchEvent(new Event('online'))")
    p.wait_for_function('!Object.keys(localStorage).some(k=>k.startsWith("bmsk.design.actions.")) && designJournal.innerText.includes("Отправлено на печать")')
    assert journal.inner_text().count('Отправлено на печать')==1
    print('PASS replay after lost acknowledgement',flush=True)


def run(shot=lambda p,tag:None,route=serve):
    with subprocess.Popen(['node',str(Path(__file__).with_name('check_design_shared.cjs')),'--browser'],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE,text=True) as db:
        try:
            with sync_playwright() as pw:
                b=pw.chromium.launch(executable_path=os.getenv('BM_CHROMIUM','/usr/bin/chromium'))
                p=b.new_page(viewport={'width':390,'height':844}, locale='ru-RU',device_scale_factor=2,has_touch=True)
                check(p,db,shot,route)
                b.close()
        finally:
            db.stdin.close()


if __name__=='__main__':
    run()
