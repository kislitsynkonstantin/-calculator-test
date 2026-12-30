// Тестовый расчёт. Боевой клиент не умеет открывать tech=design.
// Эти пресеты не попадают в общую очередь, публичные ссылки и согласование.
const designEl = id => document.getElementById(id);
const designPrice = () => DesignParams.total();
const designTitle = () => DesignParams.title();
const designHint = 'Проектирование на тесте сохраняется в этом браузере. Используйте учебные данные.';
const designFields = ['clientName','contractNumber','contractDate'];
const designProject = Object.assign(Array(12).fill(0), {_design:true});
function designCalc() {
  const price = designPrice();
  designProject[0] = designTitle();
  designProject[1] = designProject[2] = designProject[3] = price;
  selectedProject = designProject;
  _currentTotal = window._итогДоСкидки = window._итогСоСкидкой = price;
  window._скидкаПроцент = 0;
  _secTotalsCache = {design:price};
  designEl('totalDisplay').textContent = designEl('discountDisplay').textContent = fmt(price);
  designEl('resultProjectName').textContent = designProject[0];
  for(const id of ['printPreviewWrap','paymentPlanBtn']) designEl(id).style.pointerEvents='';
  for(const id of ['printPreviewBtn','paymentPlanBtn']) designEl(id).style.opacity = price ? '1' : '0.55';
  designSyncPlan();
  const active = activePresetId && designRecords()[activePresetId];
  designEl('dpSave').textContent = active ? 'Сохранить изменения' : 'Сохранить пресет';
  if (!designEl('designStatus').textContent) designEl('designStatus').textContent = designHint;
}
function designChanged(resetPlan=false){
  if(currentTech !== 'design')return;
  if(resetPlan){
    ppState={};
    designClearPaymentSelection();
  }
  designCalc();
  пометитьПресетГрязным();
}
function designClearDetails(keepCustomer) {
  for (const id of [...designFields,...CD_FIELDS.map(f=>f[0])]){
    if (keepCustomer && (id==='clientName'||/^cd(Phone|Email|RegAddress|BirthDate|Passport)/.test(id)))continue;
    designEl(id).value='';
  }
  designEl('contractDate').classList.add('empty');
  if(!keepCustomer)window.DesignContacts?.restore(null);
  updateContractDataStatus();
}
function designLeave(next,opts) {
  if(opts?.вЖурнал) {
    if (_presetDirty && activePresetId) автосохранитьПресет();
    отвязатьОтСохранённого();
    designClearDetails(true);
  }
  designEl('designStatus').textContent=designHint;
  clearTimeout(_автосейвТаймер);
  _presetDirty=false;
}
function designReset(cfg) {
  clearTimeout(_автосейвТаймер);
  if(cfg.project!==false) отвязатьОтСохранённого();
  if(cfg.project!==false || cfg.checkedOptions!==false) DesignParams.reset();
  if(cfg.requisites!==false) designClearDetails(false);
  if(cfg.paymentPlan!==false) сбросПлатёжногоПлана();
  designEl('designStatus').textContent=designHint;
  designChanged();
  if (cfg.project !== false) {
    _напоминаниеСнято = false;
    _позжеДо = 0;
    обновитьНапоминаниеСохранить();
  }
  showToast('Проектирование сброшено');
}
function designSnapshot(){
  const price=designPrice();
  return {
    version:1,tech:'design',savedAt:new Date().toISOString(),
    design:DesignParams.snapshot(),project:{name:designTitle(),data:[...designProject]},
    totalNum:price,total:fmt(price),checkedOptions:{},customOptions:{},
    manager:designEl('managerName').value, client:designEl('clientName').value.trim(),
    contractNumber:designContractBase(designEl('contractNumber').value),contractDate:designEl('contractDate').value,
    contactId:window.DesignContacts?.snapshot() || null,
    contractData:Object.fromEntries(CD_FIELDS.map(([k])=>[k,designEl(k).value])),
    contractsConfig:structuredClone(contractsConfig),ppState:structuredClone(ppState),
    paymentOverride:paymentOverride && {...paymentOverride},
    cashOrder:ордерДляСохранения(),invoice:structuredClone(invoiceState)
  };
}
function designRestore(state) {
  DesignParams.init();
  DesignParams.restore(state.design);
  designEl('managerName').value=state.manager||'';
  designEl('clientName').value=state.client||'';
  designEl('contractNumber').value=state.contractNumber||'';
  designEl('contractDate').value=state.contractDate||'';
  designEl('contractDate').classList.toggle('empty',!state.contractDate);
  CD_FIELDS.forEach(([k])=>designEl(k).value=state.contractData?.[k]||'');
  updateContractDataStatus();
  contractsConfig=составПоУмолчанию();
  contractsNextId=2;
  ppState=structuredClone(state.ppState||{});
  const steps=state.contractsConfig?.[0]?.payments;
  if (Array.isArray(steps) && steps.length && steps.length===ppState[1]?.amounts?.length) {
    contractsConfig[0].payments=steps.map((step,i)=>({
      label:String(step?.label||'Этап '+(i+1)),sub:String(step?.sub||''),
      pct:ppState[1].pcts?.[i]||0,custom:!!step?.custom
    }));
  }
  invoiceState=state.invoice?.byContract ? structuredClone(state.invoice) : {byContract:{}};
  paymentOverride=state.paymentOverride?.mode==='cash' ? {base:'invoice',mode:'cash'} : null;
  ордерИзСохранённого(state.cashOrder);
  designEl('designStatus').textContent=designHint;
  designCalc();
}
function designReady(s){
  return !!(s?.totalNum>0 && s.client?.trim() && s.contractNumber && s.contractDate &&
    s.contractData?.cdPhone?.trim() && s.contractData?.cdEmail?.trim() &&
    (s.design?.building!=='Другое'||s.design.other?.trim()));
}
function designSave(){
  if(!DesignParams.valid())return;
  const state=designSnapshot();
  if(!designReady(state)){
    const msg='Укажите заказчика, номер и дату договора, телефон и почту.';
    designEl('designStatus').textContent=msg;
    showToast(msg);
    const missing=designFields.find(k=>!designEl(k).value.trim());
    if(missing) designEl(missing).focus(); else openContractDataModal();
    return;
  }
  const current=designRecords()[activePresetId];
  const name=current?.name || [state.client,designTitle(),new Date().toLocaleDateString('ru-RU')].join(' · ');
  if(designStore(name,state,current?.id,true)){
    designBoardStage=current?.designStage||'new';
    открытьДоску();
  }
}
function designKey(){
  return _sbUser?.id ? 'bmsk.design.v1.'+_sbUser.id : null;
}
// Не присваиваем shortCode/sharedId: эти поля участвуют в синхронизации и публикации.
function designNewCode(p,records){
  return новыйКодПресета(p.state?.contractNumber,{..._пресеты,...records});
}
function designRecords(strict=false){
  const key=designKey();
  if(!key)return {};
  let records;
  try {
    records=JSON.parse(localStorage.getItem(key)||'{}');
    if (!records || typeof records!=='object'||Array.isArray(records))throw Error('Формат данных');
  } catch(e){
    if(strict)throw e;
    console.warn('[design] read',e.name);
    return {};
  }
  const valid=Object.fromEntries(Object.entries(records).filter(([id,p])=>
    /^preset_[a-zA-Z0-9_-]+$/.test(id) && id===p?.id && p.state?.tech==='design'));
  // Старые пресеты получают номер один раз без изменения названия, суммы и даты.
  const seen=new Set(), missing=[];
  for(const p of Object.values(valid)){
    if(typeof p.localCode==='string' && /^\d{6}$/.test(p.localCode) && !seen.has(p.localCode))seen.add(p.localCode);
    else missing.push(p);
  }
  if(missing.length){
    try{
      for(const p of missing)p.localCode=designNewCode(p,valid);
      localStorage.setItem(key,JSON.stringify(records));
    }catch(e){
      if(strict)throw e;
      for(const p of missing)delete p.localCode;
      console.warn('[design] preset number',e.name);
    }
  }
  return valid;
}
function designRemove(id){
  const records=designRecords(true);
  delete records[id];
  if(designKey())localStorage.setItem(designKey(),JSON.stringify(records));
}
function designPersist(p){
  const key=designKey();
  if(!key)throw Error('Для сохранения войдите в аккаунт');
  const records=designRecords(true);
  const localCode=records[p.id]?.localCode || designNewCode(p,records);
  const clean={id:p.id,localCode,name:p.name,savedAt:p.savedAt,state:p.state,starred:!!p.starred,designStage:p.designStage||'new'};
  if(JSON.stringify(records[p.id])===JSON.stringify(clean))return;
  records[p.id]=clean;
  localStorage.setItem(key,JSON.stringify(records));
}
function designStore(name,state,id,quiet=false){
  try{
    const existing=id && designRecords()[id];
    if(id && !existing)return;
    const p={...existing,id:id||'preset_design_'+Date.now(),state,savedAt:state.savedAt};
    p.name=имяПриСохраненииНомера({name},state.contractNumber);
    designPersist(p);
    clearTimeout(_автосейвТаймер);
    _presetDirty=false;
    if(activePresetId!==p.id)setActivePreset(p.id);
    designEl('dpSave').textContent='Сохранить изменения';
    designEl('designStatus').textContent=designReady(state)
      ? 'Сохранено в этом браузере · На доске проектирования'
      : 'Черновик сохранён в этом браузере. Заполните данные договора для доски.';
    if(!quiet)showToast('Пресет сохранён в этом браузере');
    if(designEl('presetPanel').classList.contains('open')) renderPresetList();
    return p.id;
  }catch(e){
    designEl('designStatus').textContent='Не удалось сохранить проект в этом браузере.';
    showToast(designEl('designStatus').textContent);
    console.warn('[design] save',e.name);
  }
}
async function designLoad(p,onLogin){
  const user=_sbUser?.id;
  if(!user||!designRecords()[p.id])return false;
  if(activePresetId && _presetDirty)автосохранитьПресет();
  exitSharedMode();
  clearTimeout(_автосейвТаймер);
  _presetDirty=false;
  _идётВосстановление++;
  try{
    if(currentTech!=='design')await switchTech('design');
    if(currentTech!=='design'||user!==_sbUser?.id)return false;
    setActivePreset(p.id);
    restoreState(p.state);
    renderPresetList();
    closePresetPanel();
    if(!onLogin)window.scrollTo(0,0);
    return true;
  }finally{_идётВосстановление--;}
}

let designBoardStage='new';
const designStagesList={new:'Новые',active:'В работе',done:'Завершены'};
function designBoardSwitch(enabled,opening=false){
  window.designBoardActive=enabled;
  const panel=designEl('boardPanel');
  panel.classList.toggle('show-design',enabled);
  designEl('designBoard').hidden=!enabled;
  designEl('boardCaption').textContent=enabled?'Стоимость проектов':'Согласовано и подписано';
  designEl('boardKind').querySelectorAll('button').forEach((b,i)=>b.setAttribute('aria-pressed',String(!!i===enabled)));
  свернутьПоискДоски(false);
  if(!opening){
    отрисоватьДоску();
    if(!enabled)загрузитьДоску(!!_доска.когда);
  }
}
function designBoardRender(){
  const q=designEl('boardQ').value.trim().toLowerCase();
  const list=Object.values(designRecords()).filter(p=>designReady(p.state) &&
    [p.name,p.state.client,p.state.contractNumber,p.state.manager,p.state.project.name].join(' ').toLowerCase().includes(q))
    .sort((a,b)=>Date.parse(b.savedAt)-Date.parse(a.savedAt));
  designEl('boardSum').textContent=fmt(list.reduce((n,p)=>n+p.state.totalNum,0));
  const root=designEl('designBoard');
  const tabs=document.createElement('div'),cols=document.createElement('div');
  tabs.className='dsk-tabs';cols.className='dsk-board';
  root.replaceChildren(tabs,cols);
  for(const [key,title] of Object.entries(designStagesList)){
    const group=list.filter(p=>(p.designStage||'new')===key);
    const tab=document.createElement('button');
    tab.textContent=title+' · '+group.length;
    tab.setAttribute('aria-pressed',String(designBoardStage===key));
    tab.onclick=()=>{designBoardStage=key;designBoardRender()};
    tabs.append(tab);
    const col=document.createElement('section');
    col.className='dsk-col'+(designBoardStage===key?' cur':'');
    col.innerHTML='<div class="dsk-ch"><span class="dsk-dot" style="background:var(--pc-fill)"></span><span class="dsk-cn">'+title+'</span><span class="dsk-cnt">'+group.length+'</span></div><div class="dsk-auto">В этом браузере</div><div class="dsk-list"></div>';
    const cards=col.lastElementChild;
    if(!group.length)cards.innerHTML='<div class="dsk-empty">'+(q?'Ничего не найдено':'Пусто')+'</div>';
    for(const p of group){
      const card=document.createElement('div'),s=p.state;
      card.className='design-board-card';
      card.innerHTML='<button class="design-load"><span class="dsk-cl"></span><span class="dsk-nm2"></span><span class="dsk-sub"></span><span class="dsk-k"></span></button><div class="dsk-foot"></div>';
      const open=card.firstElementChild;
      [s.client,s.project.name,'№ '+s.contractNumber+' · '+s.contractDate.split('-').reverse().join('.'),fmt(s.totalNum)]
        .forEach((text,i)=>open.children[i].textContent=text);
      open.onclick=()=>{закрытьДоску();loadPreset(p.id)};
      for(const [stage,label] of Object.entries(designStagesList)){
        if(stage===key)continue;
        const move=document.createElement('button');
        move.textContent=stage==='done'?'Завершить':stage==='new'?'В новые':label;
        move.onclick=()=>{
          const current=designRecords()[p.id];
          if(current)designPersist({...current,designStage:stage});
          designBoardStage=stage;designBoardRender();
        };
        card.lastElementChild.append(move);
      }
      cards.append(card);
    }
    cols.append(col);
  }
}

document.addEventListener('input',event=>{
  if(currentTech==='design' && (designFields.includes(event.target.id)||event.target.id==='managerName')){
    пометитьПресетГрязным();
  }
});
