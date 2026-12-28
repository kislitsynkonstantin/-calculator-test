"""Offline test. Record requests in the Apply handler before any timer can fire."""
import os,subprocess
from pathlib import Path
os.environ.setdefault("BM_ROOT",str(Path(__file__).resolve().parents[2]))

from playwright.sync_api import sync_playwright
import check_shared_lock_btn as c
seed=r"""async () => {
  await loadSbProfile();
  applyUiStyle('blank',false);
  selectProjectOption(0);
  await new Promise(r=>setTimeout(r,850));
  document.getElementById('contractNumber').value='71452';
  const add=(section,name,price)=>getCustomOpts(section).push({id:customIdCounter++,name,price,checked:true});
  add('interior','Отделка',50000); add('engineering','Инженерка',123456);
  contractsConfig.forEach(c=>c.sections=c.sections.filter(k=>k!=='engineering'));
  contractsConfig.push({id:7,name:'Инженерка',color:'#137788',sections:['engineering']});
  contractsNextId=8;
  calc();
  window.preset=(id,shortCode,s)=>({id,shortCode,name:id,state:structuredClone(s),savedAt:new Date().toISOString()});
  const original=collectState(); delete original.contractDiscounts;
  saveAllPresets({old:preset('old','654321',original),own:preset('own','451480',original)});
  await loadPreset('own');
  await new Promise(r=>setTimeout(r,600));
}"""
def check(b,url):
 p=b.new_page(viewport={'width':1440,'height':900},has_touch=True,service_workers='block')
 p.set_default_timeout(45000)
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 def route(r):
  from urllib.parse import unquote,urlparse
  from pathlib import Path
  root=Path(os.environ['BM_ROOT'])
  f=(root/unquote(urlparse(r.request.url).path).lstrip('/')).resolve()
  if r.request.url.startswith(url) and f.is_relative_to(root) and f.is_file():r.fulfill(path=f)
  else:r.abort()
 p.route('**/*',route)
 if os.getenv('REV'):
  data=subprocess.check_output(['git','-C',os.environ['BM_ROOT'],'show',os.getenv('REV')+':index.html'])
  p.route(url+'index.html',lambda r:r.fulfill(content_type='text/html; charset=utf-8',body=data))
 p.add_init_script(c.ЗАГЛУШКА+'\n'+c.ТАБЛИЦЫ_JS)
 p.goto(url+'index.html',wait_until="domcontentloaded",timeout=60000)
 p.wait_for_function('window._sbProfile && !!_sbUser')
 e=p.evaluate
 p.add_style_tag(content="".join("@font-face{font-family:"+f+";font-weight:100 900;src:url('/assets/fonts/"+f.lower()+".woff2') format('woff2')}" for f in ['Geologica','Unbounded']))
 e(seed)

 scenario(p,e,errors)
 assert not errors,errors
def scenario(p,e,errors):
 p.wait_for_timeout(1800)
 result=e("""async()=>{
 const traces=[],from=_sb.from;
 _sb.from=function(name){
   const target=from.call(this,name);
   if(['presets','preset_links'].includes(name)){
    for(const m of ['upsert','update']){
     const fn=target[m];
     target[m]=function(payload,...args){
       traces.push([name,m,payload.discount?.contractDiscounts?.[0]?.value,payload.state?.contractDiscounts?.[0]?.value,!!payload.spec_state]);
       return fn.call(this,payload,...args)
     }
    }
   }
   return target;
 };
 const submit=(value,apply=true)=>{
   cdOpenSettings();
   if(!cdDialog.open)throw Error('blocked');
   const field=cdDialog.querySelector('.item input');
   field.value=value;
   field.dispatchEvent(new Event('input'));
   if(apply)cdApply.click();else cdDialog.close();
 };
 const original=collectState();
 submit(5,false);
 const cancelled=traces.length;
 submit(3);
 const personal=traces.splice(0);
 await new Promise(r=>setTimeout(r,1700));
 const later=traces.splice(0);
 const row={short_code:'314159',name:'fixture',author_id:'friend',is_public:true,locked:false,preset_id:'published',state:original,...splitStateToGranular(original)};
 __ТАБЛИЦЫ.preset_links=[row];
 await openSharedPreset('314159');
 await new Promise(r=>setTimeout(r,800));
 const opened=traces.splice(0);
 collabSectionChanged('disc');
 submit(7);
 const shared=traces.splice(0);
 exitSharedMode();
 await new Promise(r=>setTimeout(r,1800));
 return {cancelled,personal,later,opened,shared,after:traces};
}""")
 print(result,errors,flush=True)
 assert result['personal']==[['presets','upsert',None,3,False]]
 assert result['shared']==[['preset_links','update',7,7,False]]
 assert not any(result[k] for k in ['cancelled','opened','later','after'])

with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
 check(b,'http://127.0.0.1:7878/')
 b.close()
