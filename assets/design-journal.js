// В журнале — подтверждённые действия. Личные версии и публикации запрашиваются
// разными ключами. Номер на карточке и имя заказчика ключами доступа не служат.
const DesignJournal = (() => {
  const target = p => p.remote ? {p_shared:p.id,p_preset:null} : {p_shared:null,p_preset:p.id};
  let view;
  const same = (v,p) => v && p && v.user===_sbUser?.id && v.id===p.id && v.remote===!!p.remote;
  const visible = v => v===view && v.el.isConnected && same(v,DesignShare.current());
  const esc = v => escapeHtml(String(v ?? ''));
  const label = value => esc(value).replace(/\d{4,}/g,n=>n.replace(/\B(?=(\d{3})+(?!\d))/g,' '));
  function stop(){view=null;}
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
      (v.error?'<div class="pc-lg-empty" role="alert">Не удалось загрузить журнал. Проверьте подключение.</div>':'')+
      '<div class="pc-row pc-lg-foot">'+(v.next?'<button type="button" data-act="dj-more">Показать ещё</button>':'<span class="dj-count">Записей: '+v.rows.length+'</span>')+
      '<button type="button" data-act="dj-refresh">'+(v.error?'Повторить':'Обновить')+'</button></div>';
    v.el.parentElement.scrollTop=scroll;
    if(focused)v.el.querySelector('[data-event="'+focused+'"]')?.focus({preventScroll:true});
  }
  async function load(v,more=false){
    const seq=++v.seq;
    v.el.setAttribute('aria-busy','true');
    try{
      const {data,error}=await withTimeout(_sb.rpc('design_journal',{
        ...target(v),p_before:more?v.rows.at(-1)?.id:null
      }),15000,'design journal');
      if(!visible(v)||seq!==v.seq)return;
      if(error||!Array.isArray(data))throw error||Error();
      v.rows=more?v.rows.concat(data):data;
      v.next=data.length===50;
      v.error=false;
    }catch(e){
      if(!visible(v)||seq!==v.seq)return;
      v.error=true;
    }
    v.el.setAttribute('aria-busy','false');
    render(v);
  }
  function mount(card){
    const el=card.querySelector('#designJournal');
    const p=el && DesignShare.current();
    if(!p){stop();return;}
    view={el,id:p.id,user:_sbUser.id,remote:!!p.remote,seq:0,rows:[],open:new Set()};
    load(view);
  }
  function refresh(){
    if(view && visible(view))load(view);
  }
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
  async function action(p,kind){
    if(!p || !p.id || !_sbUser)return;
    const user=_sbUser.id;
    try{
      if(!p.remote && DesignCloud.pending(p))await DesignCloud.sync(false);
      if(_sbUser?.id!==user)return;
      const {error}=await withTimeout(_sb.rpc('design_journal_action',{...target(p),p_action:kind}),15000,'design action');
      if(error)throw error;
      if(same(view,p))refresh();
    }catch(e){console.warn('[design] journal action',e?.code||e?.name);}
  }
  return {panel,mount,click,refresh,action,stop};
})();
