// У проекта собственный UUID. Шестизначный номер может совпасть с номером строительного пресета.
window.DesignChat = (() => {
  const drafts = new Map();
  let current = null;
  const size = 50;
  function panel(id) {
    return '<div class="pc-pane on" id="designChat" data-project="'+escapeHtml(id)+'" role="tabpanel" aria-labelledby="pcTab-chat">'+
      '<div class="pc-chl" role="log" aria-label="Сообщения проекта"><div class="pc-wait">Загружаем сообщения…</div></div>'+
      '<div class="design-chat-status" role="status"></div>'+
      '<div class="pc-chc"><div class="pc-chin">'+
      '<textarea rows="1" maxlength="4000" placeholder="Сообщение" aria-label="Сообщение" enterkeyhint="send"></textarea>'+
      '<button class="pc-chsend" type="button" aria-label="Отправить" disabled>'+ЗНАЧОК_ОТПРАВИТЬ+'</button></div></div></div>';
  }
  function stop() {
    clearTimeout(current?.timer);
    current=null;
  }
  function clear() {
    document.getElementById('designChat')?.replaceChildren();
    stop();
    drafts.clear();
  }
  function active(thread) {
    return current===thread && thread.box.isConnected && thread.user===_sbUser?.id &&
      thread.id===DesignShare.current()?.publication?.id;
  }
  function buttons(t) {
    t.send.disabled=t.draft.busy || !t.field.value.trim() || !t.ready;
    t.field.readOnly=t.draft.busy;
    t.send.classList.toggle('pc-busy',t.draft.busy);
    t.status.textContent=t.draft.error || t.error || '';
  }
  function render(t,older=false) {
    const bottom=t.list.scrollHeight-t.list.scrollTop-t.list.clientHeight;
    const rows=[...t.messages.values()].sort((a,b)=>a.created_at.localeCompare(b.created_at)||a.id.localeCompare(b.id));
    const html=(t.more?'<button type="button" class="pc-ch-retry">Показать предыдущие</button>':'')+
      rows.map(m=>{
        const mine=m.author_id===t.user;
        const stamp=new Date(m.created_at).toLocaleString('ru-RU',{day:'2-digit',month:'2-digit',year:'2-digit',hour:'2-digit',minute:'2-digit'});
        return '<div class="pc-chm'+(mine?' me':'')+'"><div class="pc-chb">'+
          '<div class="pc-chw"><b>'+escapeHtml(mine?'Вы':имяКратко(m.author_name))+'</b> '+escapeHtml(stamp)+'</div>'+
          '<div class="pc-chx" dir="auto">'+escapeHtml(m.body)+'</div></div></div>';
      }).join('') || '<div class="pc-lg-empty pc-ch-empty"><b>Сообщений пока нет</b>Напишите коллегам о проекте.</div>';
    if(t.html===html)return;
    const oldTop=t.list.scrollTop;
    t.list.innerHTML=html;
    t.list.scrollTop=older ? t.list.scrollHeight-t.list.clientHeight-bottom :
      (!t.html || bottom<40 ? t.list.scrollHeight : oldTop);
    t.html=html;
  }
  async function load(t,older=false) {
    if(!active(t) || t.loading)return;
    clearTimeout(t.timer);
    t.loading=true;
    try {
      if(document.hidden)return;
      // Один запрос проверяет доступ к публикации и возвращает только её сообщения.
      const options={foreignTable:'design_preset_messages'};
      const query=_sb.from('design_shared_presets')
        .select('id,design_preset_messages(id,author_id,author_name,body,created_at)')
        .eq('id',t.id).eq('is_public',true)
        .order('created_at',{...options,ascending:false}).order('id',{...options,ascending:false});
      // Берём дополнительную строку для кнопки истории. При новых сообщениях
      // сохраняем уже прочитанные страницы, не сдвигая окно просмотра.
      const start=older ? t.messages.size : 0;
      const {data,error}=await query.range(start,start+size,options).maybeSingle();
      if(!active(t))return;
      if(error)throw error;
      if(!data) {
        t.box.innerHTML='<div class="pc-lg-empty">Проект снят с публикации. Чат недоступен.</div>';
        stop();
        DesignShare.load();
        return;
      }
      if(data.id!==t.id || !Array.isArray(data.design_preset_messages))throw Error('chat');
      const rows=data.design_preset_messages;
      // Если за время отсутствия пришла целая страница, историю можно догрузить заново.
      if(!older && rows.length>size && !rows.some(row=>t.messages.has(row.id)))t.messages.clear();
      if(older || !t.messages.size)t.more=rows.length>size;
      for(const row of rows.slice(0,size))t.messages.set(row.id,row);
      t.error='';
      t.ready=true;
      render(t,older);
    } catch {
      if(!active(t))return;
      if(!t.ready)t.list.innerHTML='<div class="pc-lg-empty pc-ch-empty">Не удалось загрузить чат.<br><button type="button" class="pc-ch-retry">Повторить</button></div>';
      else t.error='Не удалось обновить чат. Попробуем ещё раз.';
    } finally {
      t.loading=false;
      if(active(t)) {
        buttons(t);
        t.timer=setTimeout(()=>load(t),6000);
      }
    }
  }
  async function send(t) {
    if(!active(t) || t.send.disabled)return;
    const d=t.draft, body=d.text.trim();
    if(!body || d.busy)return;
    d.busy=true;
    d.error='';
    if(!d.token)d.token=новыйИдЧата();
    buttons(t);
    let row;
    try {
      const {data,error}=await _sb.rpc('send_design_message',{p_design_id:t.id,p_id:d.token,p_body:body});
      const result=Array.isArray(data)?data[0]:data;
      if(error || result?.id!==d.token || result.design_id!==t.id || result.author_id!==t.user)throw error||Error('chat');
      row=result;
      d.text=''; d.token=null;
    } catch {
      d.error='Не удалось отправить. Текст сохранён. Повторите отправку.';
    } finally {
      d.busy=false;
      // Пока шёл ответ, окно могли закрыть, открыть заново или сменить пресет.
      const next=current;
      if(next?.draft===d && active(next)) {
        if(row) {
          next.messages.set(row.id,row);
          render(next);
          next.list.scrollTop=next.list.scrollHeight;
        }
        next.field.value=d.text;
        ростПоляЧата(next.field);
        buttons(next);
      }
    }
  }
  function mount(card) {
    stop();
    const box=card.querySelector('#designChat');
    if(!box || !_sbUser?.id)return;
    const id=box.dataset.project, user=_sbUser.id, key=user+'/'+id;
    const draft=drafts.get(key)||{text:'',busy:false};
    drafts.set(key,draft);
    const t=current={box,id,user,draft,messages:new Map(),list:box.querySelector('.pc-chl'),
      field:box.querySelector('textarea'),send:box.querySelector('.pc-chsend'),status:box.querySelector('.design-chat-status')};
    t.field.value=draft.text;
    t.field.oninput=()=>{
      draft.text=t.field.value;draft.token=null;draft.error='';
      ростПоляЧата(t.field);
      buttons(t);
    };
    t.field.onkeydown=e=>{
      if(e.key==='Enter' && !e.shiftKey && !e.isComposing){e.preventDefault();send(t);}
    };
    t.send.onclick=()=>send(t);
    t.list.onclick=e=>{if(e.target.closest('.pc-ch-retry'))load(t,t.ready);};
    buttons(t);
    ростПоляЧата(t.field);
    load(t);
  }
  return {panel,mount,stop,clear};
})();
