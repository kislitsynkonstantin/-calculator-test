from pathlib import Path
import sys,os
from playwright.sync_api import sync_playwright
sys.path.insert(0,str(Path(__file__).resolve().parent))
import check_shared_lock_btn as fixture
from check_capture_fonts import load_fonts
root=Path(__file__).resolve().parents[2]
entry='https://test.calculator.baniamsk.ru/'
html=(root/'index.html').read_bytes()
errors=[]
def create(br):
    p=br.new_context(service_workers="block",viewport={"width":390,"height":866},device_scale_factor=2,is_mobile=True,has_touch=True).new_page()
    p.route('**/*',lambda r:r.fulfill(body=html,content_type='text/html; charset=utf-8') if r.request.url==entry else r.abort())
    load_fonts(p)
    p.add_init_script(fixture.ЗАГЛУШКА+'\n'+fixture.ТАБЛИЦЫ_JS+"""
        __ТАБЛИЦЫ.profiles[0].is_active=true
        __ТАБЛИЦЫ.profiles[0].role=(window.top===window&&sessionStorage.getItem('fixtureRole'))||"admin"
    """)
    p.on('pageerror',lambda e: errors.append(str(e)[:175]))
    p.set_default_timeout(18000)
    p.goto(entry,timeout=85000,wait_until="domcontentloaded")
    ready(p)
    return p
def ready(p):
    p.wait_for_function('!!window._sbProfile&&!!_sbUser&&PROJECTS.length>0',timeout=40000)
    p.evaluate("""async()=>{applyUiStyle('blank',false);applyTone('bmsk',false);
    document.getElementById('pricingErrorScreen')?.style.setProperty('display','none');}""")
    p.wait_for_timeout(400)
def account():
    p.evaluate("()=>{openSettings();switchSettingsTab('acc')}")
    p.wait_for_timeout(420)

shots=Path(os.getenv('BM_SHOTS','/tmp'))
def verify(role):
    state=p.evaluate("""()=>[accountRole(),_sbProfile.role,__ТАБЛИЦЫ.profiles[0].role,
        isAdminOrEditor(),местоСогласования(),markAccess('batch'),естьЛогРазвития()]""")
    assert state==['admin',role,'admin',role in ('admin','editor'),
        dict(editor='price',manager='').get(role,'check'),role!='manager',role=='admin'],state
    assert p.locator('#managerSimExit').is_visible()==(role!='admin')
    assert p.locator('#managerSimToggle').is_checked()==(role!='admin')
    assert p.locator('.sim-roles input:checked').input_value()==('manager' if role=='admin' else role)

with sync_playwright() as w:
    b=w.chromium.launch(executable_path=os.environ.get('BM_CHROMIUM','/usr/bin/chromium'))
    p=create(b)
    p.evaluate("applyThemeMode('light')")
    account()
    slider=p.locator('.sim-choice .st-toggle')
    for width,height in [(1440,900),(834,1194),(390,844),(320,720)]:
        p.set_viewport_size(dict(width=width,height=height))
        for role in ['admin','manager','specialist','editor']:
            if role=='manager': slider.click()
            elif role!='admin': p.locator('#sim-'+role).click()
            p.wait_for_timeout(370)
            verify(role)
            assert p.locator('.sim-roles').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
            if width!=320:p.screenshot(path=shots/f'{role}-{width}.png')
        p.locator('#managerSimExit').click()
        verify('admin')
        print(width,'PASS',flush=True)
    p.set_viewport_size(dict(width=390,height=844))
    p.locator('#sim-specialist').click()
    assert p.evaluate('_sbProfile.role')=='admin'
    p.evaluate('loadSbProfile()')
    slider.click()
    verify('specialist')
    p.reload(timeout=85000,wait_until='domcontentloaded')
    ready(p)
    account()
    verify('specialist')
    slider.click()
    verify('admin')
    for role in ['editor','manager','specialist']:
        p.evaluate("""async role=>{__ТАБЛИЦЫ.profiles[0].role=role;await loadSbProfile();renderSettingsBody()}""",role)
        assert not p.locator('.sim-roles').count()
        assert p.locator('#managerSimToggle').count()==int(role=='editor')
        assert not p.evaluate("()=>{setManagerSim(true,'specialist');return isRoleSim()}")
        if role=='editor':
            slider.click()
            assert p.evaluate("[accountRole(),_sbProfile.role, isManagerSim()]")==['editor','manager',True]
            p.locator('#managerSimExit').click()
            assert p.evaluate('_sbProfile.role')=='editor'
    assert not errors,errors
    print('Reload, exit and editor restrictions PASS')
    b.close()
