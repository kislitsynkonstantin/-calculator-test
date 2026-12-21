"""Четыре роли, свой и чужой общий пресет под замком, подпись и приватный просмотр."""
from check_specialist_shared import SETUP, CHECK_FIELDS, сервер, хром, ЗАГЛУШКА, ТАБЛИЦЫ_JS, sync_playwright

LOCK = """role => {
  _sbProfile.role=role;
  const row=window.__ТАБЛИЦЫ.preset_links[0];
  row.locked=_sharedPresets[0].locked=true;
  window.calls=[];
  // Проверяем, что обработчик на холсте получил событие, даже если сам отменил его.
  let received=false;
  const canvas=document.getElementById('imageCanvas');
  canvas.addEventListener('drop',()=>{received=true},{once:true});
  canvas.dispatchEvent(new DragEvent('drop',{bubbles:true,cancelable:true,dataTransfer:new DataTransfer()}));
  if (!received) throw Error('Холст не принял снимок');
  window.__RPC.update_locked_preset_details=({p_code,p_section,p_patch})=>{
    calls.push(p_section);
    if(p_code!==row.short_code || !row.locked || !row.is_public) return false;
    if(p_section==='imagesPrint'){
      row.state.printDoc.images=row.spec_state.printDoc.images=p_patch.images;
    } else {
      Object.assign(row.state,p_patch);
      Object.assign(p_section==='req'?row.requisites:row.spec_state,p_patch);
    }
    return true;
  };
}"""
CHECK_LOCK = CHECK_FIELDS + """
  test(calls.sort().join()==='canvas,imagesPrint,req',JSON.stringify(calls));
  test(row.locked && !canEditPublic(),'замок расчёта');
  test(!blocked('#imageCanvas','beforeinput'),'планировка');
  for(const key of ['disc','pp','spec']) await collabWriteSection(key);
  const sp=_sharedPresets[0];
  sp.is_public=false;
  test(blocked('#contractNumber','beforeinput') && blocked('#imageCanvas','drop'),'приватный');
  await collabWriteSection('req');
  sp.is_public=true;
  _согласование.код=sp.short_code;
  _согласование.строка={signed_at:new Date().toISOString()};
  test(blocked('#contractNumber','beforeinput') && blocked('#imageCanvas','drop'),'подпись');
  await collabWriteSection('canvas');
  test(calls.length===3,'запрещённая запись');
}"""
if __name__ == '__main__':
    server,port=сервер()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=хром(),args=['--no-sandbox'])
            url=f'http://127.0.0.1:{port}/'
            for width in (390,1440):
                pages=[]
                for role in ('specialist','manager','editor','admin'):
                    page=browser.new_page(viewport={'width':width,'height':900})
                    page.route('**/*',lambda r:r.continue_() if r.request.url.startswith(url) else r.abort())
                    page.add_init_script(ЗАГЛУШКА+'\n'+ТАБЛИЦЫ_JS)
                    page.goto(url)
                    page.wait_for_function('window._sbProfile && !!_sbUser')
                    page.evaluate(SETUP,width==1440)
                    pages.append((role,page))
                for role,page in pages:
                    page.bring_to_front()
                    page.wait_for_timeout(1600)
                    page.evaluate(LOCK,role)
                    page.evaluate(CHECK_LOCK)
                    print(width,role,'OK',flush=True)
                    page.close()
    finally:
        server.shutdown()
