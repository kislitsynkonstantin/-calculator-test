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
    p=br.new_context(service_workers="block",viewport={"width":390,"height":866},device_scale_factor=1,is_mobile=True,has_touch=True).new_page()
    p.route('**/*',lambda r:r.fulfill(body=html,content_type='text/html; charset=utf-8') if r.request.url==entry else r.abort())
    load_fonts(p)
    p.add_init_script(fixture.ЗАГЛУШКА+'\n'+fixture.ТАБЛИЦЫ_JS+"""
        __ТАБЛИЦЫ.profiles[0].is_active=true
        __ТАБЛИЦЫ.profiles[0].role=(window.top===window&&sessionStorage.getItem('fixtureRole'))||'admin'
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
with sync_playwright() as w:
 b=w.chromium.launch(executable_path=os.environ.get('BM_CHROMIUM','/usr/bin/chromium'))
 p=create(b);e=p.evaluate
 e("()=>{selectProjectOption(0);document.querySelector('#loginScreen').style.display='none'}")
 p.wait_for_timeout(900)
 p.set_default_timeout(5000)
 from check_preset_board import ДОСКА
 e(ДОСКА,'444444')
 e("""()=>{applyThemeMode('dark');appSettings.boardWho='all';открытьДоску()}""")
 p.wait_for_timeout(900)
 c=p.context.new_cdp_session(p)
 def touch(t,x,y):
  c.send('Input.dispatchTouchEvent',{'type':'touch'+t,'touchPoints':[] if t=='End' else [{'x':x,'y':y}]})
 def shot(name):p.screenshot(path=str(Path(os.environ.get('BM_SHOTS','/tmp'))/('sw-'+name+'.png')))
 def drag(x,y,dx,dy=0,save=False):
  touch('Start',x,y)
  for i in range(1,9):
   touch('Move',x+dx*i/8,y+dy*i/8)
   if save and i==6:shot('move')
  touch('End',0,0)
  p.wait_for_timeout(500)
 def check(s):
  actual=e("""()=>[ _доска.вид,document.querySelector('#boardCols .cur')?.dataset.dskCol,document.querySelector('#boardTabs [aria-pressed=true]')?.dataset.dskTab,window.__ОТКРЫТО]""")
  print(actual,flush=True)
  assert actual==[s,s,s,[]]
 for width in [1440,834,390]:
  p.set_viewport_size(dict(width=width,height=900 if width!=390 else 844))
  p.wait_for_timeout(400)
  shot(str(width))
 print(e('boardCols.innerText.slice(0,200)'), errors,flush=True)
 check('review')
 box=p.locator('.dsk-col.cur .dsk-card').first.bounding_box()
 drag(300,box['y']+68,-215,save=True)
 check('agreed')
 shot('agreed')
 drag(300,710,-220)
 check('signed')
 shot('signed')
 drag(300,730,-180)
 check('lost')
 drag(300,730,-180)
 check('lost')
 drag(60,710,220)
 check('signed')
 drag(60,710,33)
 check('signed')
 p.locator('[data-dsk-tab=agreed]').tap()
 check('agreed')
 e('''()=>{_доска.строки=[];отрисоватьДоску()}''')
 drag(70,630,200)
 check('review')
 e('''()=>{_доска.строки=Array(12).fill(__ДОСКА[0]);отрисоватьДоску()}''')
 drag(160,620,6,-280)
 check('review')
 assert e('boardOverlay.scrollTop')>0
 drag(300,420,-180)
 check('agreed')
 assert e('boardOverlay.scrollTop')==0
 assert not e("window.__ВЫЗОВЫ.some(([k])=>k.includes('lost'))")
 assert not errors, errors
 print('PASS')
 b.close()
