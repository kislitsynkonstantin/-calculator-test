// В журнале — подтверждённые действия. Личные версии и публикации запрашиваются
// разными ключами. Номер на карточке и имя заказчика ключами доступа не служат.
const DesignJournal = (() => {
  const target = p => p.remote ? {p_shared:p.id,p_preset:null} : {p_shared:null,p_preset:p.id};
  let view;
  const same = (v,p) => v && p && v.user===_sbUser?.id && v.id===p.id && v.remote===!!p.remote;
  const visible = v => v===view && v.el.isConnected && same(v,DesignShare.current());
  const esc = v => escapeHtml(String(v ?? ''));
  const label = value => esc(value).replace(/\d{4,}/g,n=>n.replace(/\B(?=(\d{3})+(?!\d))/g,' '));
  function stop(){clearTimeout(view?.timer);view=null;}
  function panel(p){
    return '<div id="designJournal" data-preset="'+esc(p.id)+'" aria-live="polite" aria-busy="true">'+
      '<div class="pc-lg-empty">Загружаем журнал…</div></div>';
  }
  function render(v){
    const html=[];
    const scroll=v.el.parentElement.scrollTop;
    const focused=v.el.querySelector('button:focus')?.dataset.event;
    let lastDay;
    for(const row of v.rows){
      const date=new Date(row.created_at);
      const day=деньЖурналаПресета(date);
      if(day!==lastDay)html.push('<li class="pc-lg-day">'+esc(day)+'</li>');
      lastDay=day;
      const details=row.details||[], more=details.length>1, id=String(row.id);
      const open=v.open.has(id);
      const time=date.toLocaleTimeString('ru-RU',{hour:'2-digit',minute:'2-digit'});
      html.push('<li class="'+(more?'pc-lg-has':'')+(open?' open':'')+'">'+
        '<time class="pc-lg-t" datetime="'+esc(row.created_at)+'">'+time+'</time>'+
        '<span class="pc-lg-w"><b>'+label(row.title)+'</b></span>'+
        (more?'<button type="button" class="pc-lg-chev" data-act="dj-expand" data-event="'+esc(id)+
          '" aria-expanded="'+open+'" aria-label="'+(open?'Свернуть':'Показать')+' подробности">'+
          '<svg aria-hidden="true" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="m6 9 6 6 6-6"/></svg></button>':'')+
        (details.length?'<span class="pc-lg-d">'+(open?details.map(label).join('<br>'):label(details[0])+
          (more?' <span class="dj-extra">ещё '+(details.length-1)+'</span>':''))+'</span>':'')+
        '<span class="dj-author">'+esc(row.actor_name)+'</span></li>');
    }
    const pending=DesignCloud.pending(DesignShare.current());
    v.el.innerHTML=(pending?'<div class="pc-st pc-warm">Новые записи появятся после синхронизации.</div>':'')+
      (html.length?'<ul class="pc-lg">'+html.join('')+'</ul>':v.error?'':'<div class="pc-lg-empty"><b>В журнале пока нет записей</b>Здесь появятся новые действия с пресетом.</div>')+
      (v.error?'<div class="pc-lg-empty" role="alert">Нет связи с журналом. Повторим автоматически.</div>':'')+
      (v.next?'<div class="pc-row pc-lg-foot"><button type="button" data-act="dj-more">Показать ещё</button></div>':'');
    v.el.parentElement.scrollTop=scroll;
    if(focused)v.el.querySelector('[data-event="'+focused+'"]')?.focus({preventScroll:true});
  }
  // Свои изменения появляются после подтверждения записи. Действия коллег
  // проверяем только в открытой вкладке, как в чате. Запросы не перекрываются.
  async function load(v,more=false){
    if(!visible(v) || document.hidden)return;
    if(v.loading){
      if(more)v.more=true;
      else v.refresh=true;
      return;
    }
    clearTimeout(v.timer);
    retry();
    v.loading=true;
    const pending=DesignCloud.pending(DesignShare.current());
    let changed=v.pending!==pending || v.error || !v.ready;
    try{
      const {data,error}=await withTimeout(_sb.rpc('design_journal',{
        ...target(v),p_before:more?v.rows.at(-1)?.id:null
      }),15000,'design journal');
      if(!visible(v))return;
      if(error||!Array.isArray(data))throw error||Error();
      if(more){
        v.rows.push(...data);
        v.next=data.length===50;
        changed=true;
      }else if(!v.ready || v.rows[0]?.id!==data[0]?.id){
        // Не сбрасываем раскрытие и загруженные страницы при появлении новых строк.
        const overlap=data.findIndex(row=>row.id===v.rows[0]?.id);
        if(overlap<0){
          v.rows=data;
          v.next=data.length===50;
        }else v.rows.unshift(...data.slice(0,overlap));
        changed=true;
      }
      v.ready=true;
      v.error=false;
    }catch(e){
      changed=!v.error;
      v.error=true;
    }finally{
      v.loading=false;
      if(visible(v)){
        v.pending=pending;
        v.el.setAttribute('aria-busy','false');
        if(changed)render(v);
        if(v.more){v.more=false;load(v,true);}
        else if(v.refresh){v.refresh=false;load(v);}
        else if(!document.hidden)v.timer=setTimeout(()=>load(v),5000);
      }
    }
  }
  function mount(card){
    stop();
    const el=card.querySelector('#designJournal');
    const p=el && DesignShare.current();
    if(!p)return;
    view={el,id:p.id,user:_sbUser.id,remote:!!p.remote,rows:[],open:new Set()};
    load(view);
  }
  function refresh(){
    if(view)load(view);
  }
  window.addEventListener('online',refresh);
  document.addEventListener('visibilitychange',()=>{
    if(document.hidden)clearTimeout(view?.timer);
    else refresh();
  });
  function click(button){
    const v=view;
    if(!v||!visible(v))return;
    if(button.dataset.act==='dj-expand'){
      const id=button.dataset.event;
      if(!v.open.delete(id))v.open.add(id);
      render(v);
    }else load(v,button.dataset.act==='dj-more');
  }
  // Открытие, экспорт и печать сами не создают новую редакцию пресета.
  // События без снимка повторяем с тем же идентификатором даже при потере ответа.
  const prefix = user => 'bmsk.design.actions.'+user+'.';
  const sending=new Set();
  async function send(key,args){
    if(sending.has(key) || args.p_user!==_sbUser?.id)return;
    if(args.p_preset && DesignCloud.pending({id:args.p_preset}))return;
    sending.add(key);
    try{
      const {error}=await withTimeout(_sb.rpc('design_journal_action',args),15000,'design action');
      if(error){
        if(['42501','22023'].includes(error.code) && args.p_user===_sbUser?.id)localStorage.removeItem(key);
        throw error;
      }
      localStorage.removeItem(key);
      if(view?.id===(args.p_preset||args.p_shared))refresh();
    }catch(e){console.warn('[design] journal action',e?.code||e?.name);}
    finally{sending.delete(key);}
  }
  function retry(){
    if(!_sbUser)return;
    const start=prefix(_sbUser.id);
    try{
      for(const key of Object.keys(localStorage).filter(k=>k.startsWith(start)).sort()){
        const args=JSON.parse(localStorage.getItem(key));
        if(args?.p_request)send(key,args);
      }
    }catch(e){console.warn('[design] journal retry',e.name);}
  }
  function action(p,kind){
    if(!p?.id || !_sbUser)return;
    const args={...target(p),p_action:kind,p_request:crypto.randomUUID(),p_user:_sbUser.id};
    const key=prefix(args.p_user)+Date.now()+'.'+args.p_request;
    try{localStorage.setItem(key,JSON.stringify(args));}
    catch(e){console.warn('[design] journal queue',e.name);}
    return send(key,args);
  }
  return {panel,mount,click,refresh,action,retry,stop};
})();
