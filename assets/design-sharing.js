// Проекты отделены от preset_links: старые клиенты принимают неизвестную технологию за Каркас.
// Список общих проектов не подмешивается в очередь личных расчётов и в согласования.
const DesignShare = (() => {
  let owner = null, rows = [], opened = null, request = 0, pending = false, failed = false;
  const account = () => window._sbProfile?.is_active === true && _sbUser?.id || null;
  const admin = () => account() && _sbProfile.role === 'admin';
  const allowed = p => !!account() && (!p.remote || p.authorId === account() || admin());
  function clear() {
    ++request;
    window.DesignChat?.clear();
    if (opened && currentTech==='design') {
      closeContractDataModal();
      designClearDetails(false);
    }
    rows = [];
    opened = owner = null;
    failed = false;
    lock(false);
  }
  function list() {
    if (owner && owner !== account()) clear();
    return rows;
  }
  function current() {
    if (currentTech !== 'design') return null;
    if (opened && owner === account()) return opened;
    return activePresetId && designRecords()[activePresetId];
  }
  function fromRow(row) {
    return {remote:true, ready:row.contract_ready, id:row.id, authorId:row.author_id, author:row.author_name,
      localCode:row.short_code, name:row.name, savedAt:row.updated_at, state:row.state,
      signedAt:row.signed_at, designStage:row.stage, publication:{id:row.id,revision:row.revision}};
  }
  const valid = r => r && r.state?.tech==='design' && (r.state.design || typeof r.contract_ready==='boolean') && r.state.project &&
    typeof r.name==='string' && typeof r.author_name==='string' && /^[0-9a-f-]{36}$/i.test(r.id)
    && /^\d{6}$/.test(r.short_code) && Number.isInteger(r.revision);
  function sharedStatus(p) {
    if (!p?.publication) return '';
    return p.remote || (p.publication.name===p.name && p.publication.savedAt===p.savedAt) ? 'Опубликован' : 'Есть изменения';
  }
  function lock(value) {
    // Показываем опубликованный снимок в калькуляторе. Возврат к другому расчёту снимает блокировку.
    document.body.classList.toggle('design-view',value);
    for (const el of document.querySelectorAll('#designParameters input,#designParameters .custom-select-trigger,#dpAuto,#dpSteps input,#clientName,#managerName,#contractNumber,#contractDate,#dcBook,#dcAttached,#paymentPlanBtn')) {
      if (value && !el.inert) { el.inert=true; el.dataset.designLock='1'; }
      if (!value && el.dataset.designLock) { el.inert=false; delete el.dataset.designLock; }
    }
    // Реквизиты можно прочитать и скопировать, не меняя данные в печатных формах.
    for (const el of document.querySelectorAll('#contractDataOverlay input:not([type=file]),#contractDataOverlay textarea')) {
      if (value && !el.readOnly) { el.readOnly=true; el.dataset.designReadonly='1'; }
      if (!value && el.dataset.designReadonly) { el.readOnly=false; delete el.dataset.designReadonly; }
    }
  }
  function leave() { opened=null; lock(false); }
  function refresh() {
    if (currentTech==='design') {
      const p=current();
      lock(!!(p?.remote || p?.signedAt));
      if (p) {
        const state=p.signedAt?'Подписан':designReady(p.state)?'На доске проектирования':'Черновик';
        designEl('designStatus').textContent=[p.remote?'Общий пресет':DesignCloud.status(p),sharedStatus(p),state,
          p.remote?'Только просмотр':''].filter(Boolean).join(' · ');
      }
      отрисоватьЗначокПресета();
      if (designEl('presetChipCard')?.classList.contains('show')) заполнитьКарточкуЗначка();
    }
    if (designEl('presetPanel').classList.contains('open')) {
      if (_presetTab==='shared') renderSharedList();
      else if (_presetTab==='my') renderPresetList();
    }
    if(window.designBoardActive && доскаОткрыта()) designBoardRender();
  }
  function adopt(row,source) {
    const p=designRecords()[row.preset_id];
    if (row.author_id!==account() || !p || (p.publication?.id!==row.id && !source)) return;
    const publication=row.is_public ? {
      id:row.id,revision:row.revision, name:row.name,
      savedAt:source ? source.savedAt : row.state.savedAt
    } : null;
    designPersist({...p,publication,localCode:row.short_code,designStage:row.stage,
      ...(row.signed_at && row.state.design ? {state:p.signedAt?p.state:{...row.state,contactId:p.state.contactId},name:row.name,signedAt:row.signed_at} : {})},true);
  }
  async function load() {
    const who=account();
    if (!who || !_sb) { clear(); return; }
    if (owner!==who) clear();
    owner=who;
    const token=++request;
    try {
      const cards=[], limit=250;
      for(let start=0;;start+=limit){
        const {data,error}=await _sb.from('design_shared_cards').select('*')
          .order('updated_at',{ascending:false}).order('id').range(start,start+limit-1);
        if (token!==request || who!==account()) return;
        if(error || !Array.isArray(data)) throw error || Error('Список недоступен');
        cards.push(...data.filter(r=>r.is_public && valid(r)));
        if (data.length<limit)break;
      }
      rows=cards;
      failed=false;
      for (const p of Object.values(designRecords())) {
        if(!p.publication) continue;
        const row=rows.find(r=>r.id===p.publication.id && r.author_id===who);
        if (!row) designPersist({...p,publication:null},true);
        else if (row.revision!==p.publication.revision) {
          // Сохранённую локально версию заменяем только подписанным снимком, не строкой из списка.
          if (row.signed_at && !p.signedAt) {
            const full=await read(row.id);
            if (token!==request || who!==account()) return;
            adopt(full);
          } else adopt(row);
        }
      }
      if(opened) {
        const row=rows.find(r=>r.id===opened.id);
        if(!row || row.revision!==opened.publication.revision)discardView();
      }
    } catch(e) {
      if(token!==request || who!==account()) return;
      rows=[]; failed=true;
    }
    refresh();
  }
  function discardView(){
    if(!opened) return;
    leave();
    if (currentTech==='design') {
      designReset({});
      showToast('Общий проект изменился. Откройте его заново.');
    }
  }
  async function read(id){
    const {data,error}=await _sb.from('design_shared_presets').select('*').eq('id',id).eq('is_public',true).maybeSingle();
    if(error || !valid(data) || !data.is_public || data.id!==id)throw Error('Проект недоступен');
    return data;
  }
  async function open(id) {
    const who=account();
    if(!who || !list().some(r=>r.id===id))return;
    try {
      const data=await read(id);
      if(who!==account())return;
      закрытьДоску();
      await designLoad(fromRow(data),false);
    } catch(e) {
      showToast('Не удалось открыть проект. Обновите список общих пресетов.');
      load();
    }
  }
  function setView(p){
    leave();
    if (p.remote) {owner=account(); opened=p;}
  }
  function confirm(title,message,button,fn) {
    const who=account();
    const icon=button==='Подписан'?значокРазмером(ЗНАЧОК_ГАЛКА,22):значокДействия('pub');
    showConfirmDialog(title,message,()=>{if (who && who===account()) fn();},button,icon);
    designEl('confirmDialog').classList.add('design-confirm');
  }
  async function write(p,action) {
    if (pending || !allowed(p)) return;
    const who=account();
    if(!p.remote) {
      const latest=designRecords()[p.id];
      if (!latest || latest.savedAt!==p.savedAt || p.publication?.revision!==latest.publication?.revision ||
          p.signedAt!==latest.signedAt || (activePresetId===p.id && _presetDirty)){
        showToast('Проект изменился. Проверьте его ещё раз.');return;
      }
    }
    pending=true;
    try {
      const publish=action==='publish';
      const pub=p.publication;
      const args=publish ? {p_id:p.id,p_code:p.localCode,p_name:p.name,
        p_state:{...p.state,contactId:null},p_revision:pub?.revision||0,
        p_stage:p.signedAt?p.designStage:'new',p_signed:!!p.signedAt}
        : {p_id:pub.id,p_revision:pub.revision,p_action:action};
      if(publish) {
        const {cdContractNumKar,cdContractNumO,...fields}=p.state.contractData;
        args.p_state.contractData=fields;
      }
      let result;
      for(let i=0;i<3;i++){
        result=await _sb.rpc(publish?'publish_design_preset':'change_design_preset',args);
        if(who!==account())return;
        if (!publish || pub || result.error?.code!=='23505')break;
        args.p_code=designNewCode(p,designRecords());
      }
      if(result.error)throw result.error;
      const row=Array.isArray(result.data)?result.data[0]:result.data;
      if(!valid(row) || row.is_public!==(action!=='retract') ||
        (publish ? (row.author_id!==who || row.preset_id!==p.id) : row.id!==pub.id))throw Error();
      ++request;
      owner=who;
      rows=rows.filter(r=>r.id!==row.id);
      if(row.is_public)rows.unshift(row);
      adopt(row,publish?p:null);
      if(opened?.id===row.id){
        if(row.is_public)opened=fromRow(row); else discardView();
      }
      designBoardStage=row.stage;
      refresh();
      showToast(({publish:'Опубликовано в «Общих»',sign:'Договор отмечен как подписанный',
        retract:'Публикация снята'})[action] || 'Этап изменён');
      await load();
    } catch(error) {
      if(who!==account())return;
      showToast(error?.code==='40001'?'Проект изменился. Проверьте актуальные данные.':'Не удалось сохранить в базе. Проверьте подключение и права.');
      if(error?.code==='40001')load();
    } finally { pending=false; }
  }
  function publish(id) {
    if(!account() || pending)return;
    if(currentTech==='design' && activePresetId===id && _presetDirty && !saveToPreset(id,true))return;
    const p=designRecords()[id];
    if(!p?.localCode || (p.signedAt && p.publication))return;
    const label=p.publication?'Обновить':'Опубликовать';
    confirm(label+' проект?', 'Все активные сотрудники смогут открыть «'+p.name+'» в «Общих». Будут доступны расчёт и заполненные реквизиты заказчика, включая паспортные данные.',label,()=>write(p,'publish'));
  }
  function change(p,action) {
    if(!p || pending || !allowed(p)) return;
    if(action==='retract'){
      if(admin() && !p.signedAt && p.publication)
        confirm('Снять с публикации?', 'Проект исчезнет из «Общих» у всех сотрудников.','Снять',()=>write(p,action));
      return;
    }
    if(!(p.ready??designReady(p.state)) || sharedStatus(p)==='Есть изменения')return;
    const sign=action==='sign';
    if(sign?p.signedAt:!p.signedAt || !['active','done'].includes(action))return;
    const apply=()=>{
      if(p.publication) return write(p,action);
      const latest=designRecords()[p.id];
      if(!latest || latest.publication || latest.savedAt!==p.savedAt || latest.signedAt!==p.signedAt){
        showToast('Проект изменился. Проверьте его ещё раз.'); return refresh();
      }
      try {
        designBoardStage=sign?'active':action;
        designPersist({...latest,designStage:designBoardStage,signedAt:sign?new Date().toISOString():p.signedAt},true);
        refresh();
        showToast(sign?'Договор отмечен как подписанный':'Этап изменён');
      } catch(e){showToast('Не удалось сохранить отметку.');}
    };
    if(sign)confirm('Договор подписан?', 'Договор № '+designContractRef(p.state.contractNumber)+' · '+p.state.client+'. После подтверждения расчёт будет закрыт для изменений.','Подписан',apply);
    else apply();
  }
  function boardRecords() {
    const local=Object.values(designRecords());
    const ids=new Set(local.map(p=>p.publication?.id));
    return local.concat(list().filter(r=>!ids.has(r.id) && (доскаКто()==='all'||r.author_id===account())).map(fromRow));
  }
  return {current,clear,list,load,open,leave,setView,refresh,sharedStatus,boardRecords,change,publish,allowed,admin,
    unavailable:()=>failed && owner===account()};
})();

function designStorageIcon(p) {
  return DesignCloud.pending(p) ? ЗНАЧОК_В_БРАУЗЕРЕ : p.publication ? ЗНАЧОК_ДЛЯ_ВСЕХ : ЗНАЧОК_В_БАЗЕ;
}
let designTab='p';
function designCard(p) {
  const s=p.state, d=s.design, ready=designReady(s), missing=designMissing(s);
  const status=DesignShare.sharedStatus(p), changed=status==='Есть изменения';
  const locked=p.remote||p.signedAt, e=t=>escapeHtml(String(t||''));
  const button=(act,label,cls='')=>`<button type="button" class="${cls}" data-act="design-${act}">${label}</button>`;
  const line=(k,v)=>`<div class="design-line"><span>${e(k)}</span><b>${e(v)||'—'}</b></div>`;
  const title=t=>'<div class="pc-k">'+t+'</div>';
  const when=t=>new Date(t).toLocaleString('ru-RU',{day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'});
  const tabs=[['p','Пресет'],['l','Журнал'],['c','Проверка'],['chat','Чат']];
  const label=p.remote?'Общий пресет':'Мой пресет';
  const header='<button type="button" class="pc-x" data-act="close" aria-label="Закрыть">'+ЗНАЧОК_КРЕСТ+'</button>'+
    '<button type="button" class="pc-big" data-act="big" aria-label="Изменить размер">'+(_пкБольшое?ЗНАЧОК_МЕНЬШЕ:ЗНАЧОК_БОЛЬШЕ)+'</button>'+
    заголовокРасчётаПресета(label,'design')+'<div class="pc-nm">'+(locked?e(p.name):заголовокОбщего({где:'мои',p,id:p.id,имя:p.name}))+
    (p.localCode?' <span class="pc-nm-code pc-code" data-code="'+p.localCode+'">'+кодКрасиво(p.localCode)+'</span>':'')+'</div>'+
    (locked?'':'<div class="rename-tip">Дважды нажмите на название, чтобы изменить</div>')+
    '<div class="pc-tabs" role="tablist">'+tabs.map(([id,name])=>`<button class="pc-tab" type="button" data-act="design-tab" data-tab="${id}" id="pcTab-${id}" role="tab" aria-selected="${designTab===id}" tabindex="${designTab===id?0:-1}">${name}</button>`).join('')+'</div>';
  let body='',foot='';
  const board=ready?button('board',p.signedAt?'Подписан':'На доске','design-mark'):
    locked?'<span class="design-mark">Черновик</span>':button('details','Реквизиты','design-mark');
  if(designTab==='chat'){
    if(p.publication) return header+DesignChat.panel(p.publication.id);
    body='<div class="pc-lg-empty pc-ch-empty"><b>Чат проекта</b>Опубликуйте пресет, чтобы обсудить проект с коллегами.</div>';
    foot=button('publish','Опубликовать','pc-pri');
  } else if(designTab==='c'){
    body=title('Готовность договора')+
      (ready?'<p>Реквизиты заполнены. Проект на доске.</p>':'<p>Нужно заполнить</p>'+
      missing.map(v=>'<div class="design-line">'+e(v)+'</div>').join('')+
      (!s.totalNum||!d.other?.trim()&&!['Дом','Баня'].includes(d.building)?'<p>Проверьте название и стоимость проекта.</p>':''));
    foot=ready?button('board','Открыть доску','pc-pri'):!locked?button('details','Заполнить реквизиты','pc-pri'):'';
  } else if(designTab==='l'){
    body=title('Последние изменения')+line(p.remote?'Последнее обновление':'Сохранено',when(p.savedAt))+
      (p.author?line('Автор',p.author):'')+(p.publication?line('Публикация',status):'')+
      (p.signedAt?line('Договор подписан',when(p.signedAt)):'')+line('Этап',ready?designStagesList[designColumn(p)]:'Черновик');
  } else {
    const saved=p.remote?'Общий · '+e(p.author):DesignCloud.pending(p)?DesignCloud.status(p):
      'Сохранён <b>'+e(датаКарточки(p.savedAt))+'</b><i aria-hidden="true">·</i>'+(status||'в «Общих» нет');
    body='<div class="pc-stl">'+значокРазмером(designStorageIcon(p),14)+'<span>'+saved+'</span></div>'+
      title('Стоимость проекта')+'<div class="design-amount"><strong>'+fmt(s.totalNum)+'</strong>'+board+'</div>'+
      title('Проектирование')+line('Объект',(d.building==='Другое'?d.other:d.building)+' · '+d.area+' м²')+
      line('Технология',d.technology)+line('Проект',d.kind)+line('Заказчик',s.client)+
      (s.contractNumber?line('Договор',designContractRef(s.contractNumber)):'')+title('Этапы')+
      Array.from(designEl('dpSteps').querySelectorAll('.dp-step'),step=>line(step.querySelector('div').firstChild.textContent,
        (step.querySelector('input').value||'—')+' раб. дн.')).join('');
    const sign=ready && !p.signedAt && !changed && DesignShare.allowed(p);
    if(!locked)body+='<div class="design-secondary">'+button('save','Сохранить')+
      (sign && !p.publication?button('sign','Подписан'):'')+'</div>';
    if(p.publication && !p.signedAt && DesignShare.admin())body+='<div class="design-secondary">'+button('retract','Снять с публикации')+'</div>';
    if(!p.remote && (!p.publication||changed))foot+=button('publish',changed?'Обновить в общих':значокРазмером(ЗНАЧОК_ДЛЯ_ВСЕХ,14)+'Опубликовать','pc-pri');
    if(sign && p.publication)foot+=button('sign','Подписан','pc-pri');
    if(!foot)foot+=ready?button('board','На доску','pc-pri'):button('shared','Общие','pc-pri');
    if(!p.remote)foot+='<button type="button" data-act="design-star" aria-label="Избранное" aria-pressed="'+!!p.starred+'" class="pc-star">'+звездаЗначка(p.starred)+'</button>';
    foot+=кнопкаВсехПресетов();
  }
  return header+'<div role="tabpanel" aria-labelledby="pcTab-'+designTab+'" class="pc-pane on">'+body+'</div>'+
    (foot?'<div class="pc-row pc-foot">'+foot+'</div>':'');
}
