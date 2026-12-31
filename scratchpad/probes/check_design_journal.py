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
    def synced():
        p.wait_for_function('!_presetDirty && !DesignCloud.pending(DesignShare.current())')
    assert not p.is_visible('#dpSave')
    p.fill('#dpRate','2800')
    synced()
    p.fill('[data-stage=ar]','15')
    synced()
    p.evaluate("""() => {
        cdEmail.value='sample@example.org';
        cdPassport.value='0000 123456';
        cdPhone.value='+7 000 000 00 00';
        onContractDataInput();
    }""")
    p.wait_for_function('!_presetDirty && !DesignCloud.pending(DesignShare.current())')
    shot(p,'stages')
    p.click('#presetChip .pc-body')
    assert not p.locator('#presetChipCard [data-act=design-save]').count()
    shot(p,'preset')
    p.click('#pcTab-l')
    journal=p.locator('#designJournal')
    journal.locator('.pc-lg-w').first.wait_for()
    text=journal.inner_text()
    assert 'Пресет создан' in text and 'Срок АР' in text and 'Стоимость проекта' in text,text
    assert not journal.locator('[data-act=dj-refresh]').count()
    assert 'Обновить' not in text and 'Сохранить' not in text
    shot(p,'journal')
    journal.locator('.pc-lg-chev').first.click()
    text=journal.inner_text()
    assert 'Телефон' in text and 'Электронная почта' in text and 'паспорта' in text,text
    assert not any(v in text for v in ('123456','@example','+7 000')),text
    shot(p,'details')
    # An independent database write with no local event must appear automatically.
    p.evaluate('''async id=>{
        const {error}=await db('manager','design_journal_action',{
            p_preset:id,p_shared:null,p_user:_sbUser.id,p_request:crypto.randomUUID(),p_action:'export'
        });
        if(error)throw Error(error.message);
    }''',key)
    p.wait_for_function('designJournal.innerText.includes("Выполнена выгрузка")')
    assert journal.locator('[aria-expanded=true]').count()==1
    p.evaluate('''() => {
        const field=document.querySelector('[data-stage=ar]');
        field.value='14';
        field.dispatchEvent(new Event('input',{bubbles:true}));
    }''')
    p.wait_for_function('designJournal.innerText.includes("15 → 14")',timeout=3500)
    print('PASS open Journal receives remote event and local edit, expanded row retained',flush=True)
    print('PASS autosave, price, stage, customer details and redaction',flush=True)
    p.click('#presetChipCard [data-act=close]')
    p.click('#paymentPlanBtn')
    p.fill('#pprow_1_0 .pp-pct','40')
    synced()
    assert p.evaluate('designRecords()[activePresetId].state.ppState[1].pcts[0]===40')
    # Hiding a focused payment field also fires change/focusout. Finish that
    # save before installing the controlled journal request below.
    p.evaluate('document.activeElement.blur();closePaymentPlan()')
    synced()
    # A successful write must never touch disk, even briefly. Sign-out waits for
    # the in-flight action rather than sending a second copy.
    assert p.evaluate("""async () => {
      window.rpc96=_sb.rpc;
      window.actionKeys=()=>Object.keys(localStorage).filter(k=>k.startsWith('bmsk.design.actions.'));
      const write=Storage.prototype.setItem;
      let writes=0,calls=0,release,settled=false;
      Storage.prototype.setItem=function(k,v){
        if(k.startsWith('bmsk.design.actions.'))writes++;
        return write.call(this,k,v);
      };
      try{
        _sb.rpc=(method,args)=>{
          if(method!=='design_journal_action')return rpc96(method,args);
          calls++;
          return new Promise(resolve=>{release=()=>resolve(rpc96(method,args));});
        };
        const send=DesignJournal.action(DesignShare.current(),'export');
        const draining=DesignJournal.drain().then(ok=>{settled=true;return ok;});
        await new Promise(r=>setTimeout(r,10));
        const waited=!settled && !actionKeys().length;
        release();
        await send;
        return await draining && waited && calls===1 && writes===0 && !actionKeys().length;
      }finally{Storage.prototype.setItem=write; _sb.rpc=rpc96;}
    }""")
    assert p.evaluate("""async () => {
      _sb.rpc=async (name,args)=>name==='design_journal_action'?{error:{code:'42501'}}:rpc96(name,args);
      try{
        await DesignJournal.action(DesignShare.current(),'export');
        return !actionKeys().length && await DesignJournal.drain();
      }finally{_sb.rpc=rpc96;}
    }""")
    print('PASS online journal actions stay in memory, drain waits, permission failure is not offline',flush=True)
    p.evaluate("""() => {
      _sb.rpc=(name,args)=>name==='save_design_private'?Promise.resolve({error:{code:'offline'}}):rpc96(name,args);
    }""")
    for days in ['16','17']:
        p.fill('[data-stage=ar]',days)
        p.wait_for_function("!_presetDirty && DesignCloud.status(DesignShare.current()).includes('в этом браузере')")
    # A private project can lose connectivity before its action RPC even starts.
    assert p.evaluate("""async () => {
      await DesignJournal.action(DesignShare.current(),'export');
      if(actionKeys().length!==1)return false;
      const user=_sbUser, request=JSON.parse(localStorage.getItem(actionKeys()[0]));
      let attempted=false;
      try{
        _sbUser={...user,id:crypto.randomUUID()};
        _sb.rpc=()=>{attempted=true;return Promise.resolve({});};
        return await DesignJournal.drain() && !attempted && actionKeys().length===1 &&
          request.p_user===user.id && request.p_preset===activePresetId;
      }finally{_sbUser=user;_sb.rpc=rpc96;}
    }""")
    p.evaluate('DesignCloud.clear()')
    assert p.evaluate('DesignCloud.sync()')
    p.wait_for_function('actionKeys().length===0')
    p.evaluate('id=>loadPreset(id)',key)
    p.click('#presetChip .pc-body')
    p.click('#pcTab-l')
    p.wait_for_function('designJournal.innerText.includes("Пресет открыт")')
    assert journal.inner_text().count('Срок АР')==4,journal.inner_text()
    assert p.input_value('[data-stage=ar]')=='17'
    print('PASS multiple offline revisions and reopening',flush=True)
    p.evaluate("""() => {
      _sb.rpc=(name,args)=>name==='design_journal'?Promise.resolve({error:{code:'offline'}}):rpc96(name,args);
    }""")
    journal.locator('[role=alert]').wait_for()
    shot(p,'retry')
    p.evaluate('_sb.rpc=rpc96')
    journal.locator('[role=alert]').wait_for(state='detached')
    assert journal.inner_text().count('Срок АР')==4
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
    p.click('#presetChipCard [data-act=close]')
    p.evaluate('''() => {
        window.reads=0;
        _sb.rpc=(method,args)=>{if(method==='design_journal')reads++;return rpc96(method,args);};
    }''')
    p.wait_for_timeout(5500)
    assert p.evaluate('reads')==0, 'closed Journal must stop polling'
    assert not errors,errors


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
