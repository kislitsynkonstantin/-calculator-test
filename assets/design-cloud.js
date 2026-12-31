// Личные проекты не попадают в общие списки. На диск пишем только очередь без подтверждения.
const DesignCloud = (() => {
  const owner = () => _sbUser?.id && window._sbProfile?.is_active === true &&
    ['manager','editor','admin','specialist'].includes(_sbProfile.role) ? _sbUser.id : null;
  const valid = (id,p) => /^preset_[a-zA-Z0-9_-]+$/.test(id) && p?.id===id &&
    p.state?.tech==='design' && p.state.design && typeof p.name==='string';
  let session;
  function clear() {
    clearTimeout(session?.retry);
    session=null;
  }
  function current(s) {return s===session && s.user===owner();}
  function open() {
    const user=owner();
    if(session?.user===user)return session;
    clear();
    if(!user)return null;
    const prefix='bmsk.design.queue.'+user+'.';
    const s={user,prefix,records:{},versions:new Map(),queue:new Map(),failed:new Set()};
    for(const key of Object.keys(localStorage)){
      if(!key.startsWith(prefix))continue;
      const id=key.slice(prefix.length), item=JSON.parse(localStorage.getItem(key));
      if(![item,...(item?.following||[])].every(x=>x?.mutation && (x.payload===null || valid(id,x.payload))))throw Error('Очередь проектов повреждена');
      s.versions.set(id,item.revision);
      s.queue.set(id,item);
      const latest=item.following?.at(-1)||item;
      if(latest.payload)s.records[id]=latest.payload;
    }
    // Старые браузерные пресеты: номер и дата сохраняются. До записи очереди исходник не удаляем.
    const legacy=localStorage.getItem(designKey());
    if(legacy){
      const old=JSON.parse(legacy);
      if(!old || Array.isArray(old) || typeof old!=='object')throw Error('Формат пресетов');
      const codes=new Set(Object.values(s.records).map(p=>p.localCode));
      for(const [id,p] of Object.entries(old)){
        if(s.queue.has(id))continue;
        if(!valid(id,p))throw Error('Формат проекта');
        if(!/^\d{6}$/.test(p.localCode)||codes.has(p.localCode))p.localCode=designNewCode(p,{...old,...s.records});
        codes.add(p.localCode);
        enqueue(s,id,p);
      }
      localStorage.removeItem(designKey());
    }
    session=s;
    return s;
  }
  function enqueue(s,id,payload){
    const item={payload,revision:s.versions.get(id)||0,mutation:crypto.randomUUID()};
    // Пока нет ответа, сохраняем порядок редакций: иначе журнал потеряет
    // промежуточные цены и сроки. Старые очереди состоят из одной записи.
    const first=s.queue.get(id);
    if(first){
      const following=[...(first.following||[]),item];
      localStorage.setItem(s.prefix+id,JSON.stringify({...first,following}));
      first.following=following;
    }else{
      localStorage.setItem(s.prefix+id,JSON.stringify(item));
      s.queue.set(id,item);
    }
    if(payload)s.records[id]=payload;
    else delete s.records[id];
  }
  function persist(id,payload){
    const s=open();
    if(!s)throw Error('Нет доступа к проектированию');
    enqueue(s,id,payload);
    s.failed.delete(id);
    sync(false);
  }
  function acknowledge(s,id,item,revision,discard=false){
    s.versions.set(id,revision);
    s.failed.delete(id);
    const key=s.prefix+id;
    const stored=JSON.parse(localStorage.getItem(key)||'null');
    const own=stored?.mutation===item.mutation &&
      stored.following?.at(-1)?.mutation===item.following?.at(-1)?.mutation;
    if(!discard && item.following?.length){
      const [next,...following]=item.following;
      const head={...next,revision,following};
      if(own)localStorage.setItem(key,JSON.stringify(head));
      s.queue.set(id,head);
    }else{
      if(own)localStorage.removeItem(key);
      s.queue.delete(id);
    }
  }
  function accept(s,row){
    const {owner_id,preset_id:id,payload,revision,mutation_id}=row;
    if(owner_id!==s.user || !Number.isInteger(revision) || revision<=(s.versions.get(id)||0) ||
       (payload!==null && !valid(id,payload)))return false;
    const active=currentTech==='design' && activePresetId===id;
    if(active && _presetDirty)автосохранитьПресет();
    const item=s.queue.get(id);
    if(item){
      if(item.mutation===mutation_id){
        acknowledge(s,id,item,revision);
        return true;
      }
      // Не затираем более свежую редакцию с другого устройства при повторе без сети.
      const latest=s.records[id];
      if(latest){
        const copy={...latest,id:'preset_design_'+crypto.randomUUID(),name:latest.name+' (копия)',
          publication:null,signedAt:null,designStage:'new',localCode:designNewCode(latest,s.records)};
        enqueue(s,copy.id,copy);
        if(active)setActivePreset(copy.id);
        showToast('Проект изменён на другом устройстве. Ваши правки сохранены в отдельной копии.');
      }else if(payload)showToast('На другом устройстве проект изменился. Удаление отменено.');
      acknowledge(s,id,item,revision,true);
    }
    s.versions.set(id,revision);
    if(payload)s.records[id]=payload;
    else delete s.records[id];
    if(active && activePresetId===id){
      if(!payload)setActivePreset(null);
      else {
        _идётВосстановление++;
        try{restoreState(payload.state);}finally{_идётВосстановление--;}
      }
    }
    return true;
  }
  async function pull(s){
    let changed=false;
    const limit=100;
    for(let start=0;;start+=limit){
      const {data,error}=await withTimeout(_sb.from('design_private_presets')
        .select('owner_id,preset_id,payload,revision,mutation_id').eq('owner_id',s.user)
        .order('preset_id').range(start,start+limit-1),15000,'design presets');
      if(!current(s))return false;
      if(error || !Array.isArray(data))throw error || Error('Нет списка проектов');
      for(const row of data)if(accept(s,row))changed=true;
      if(data.length<limit)return changed;
    }
  }
  async function run(s){
    let changed=false;
    do {
      if(s.pull){
        s.pull=false;
        try{if(await pull(s))changed=true;s.readFailed=false;}
        catch(e){s.readFailed=true;console.warn('[design] cloud read',e.code||e.name);}
      }
      if(!current(s))return false;
      for(const [id,item] of s.queue){
        if(!current(s))return false;
        try{
          const {data,error}=await withTimeout(_sb.rpc('save_design_private',{
            p_owner:s.user,p_id:id,p_payload:item.payload,p_revision:item.revision,p_mutation:item.mutation
          }),15000,'save design');
          if(!current(s))return false;
          if(error || !Number.isInteger(data) || data<=item.revision)throw error || Error('Нет подтверждения');
          acknowledge(s,id,item,data);
          if(s.queue.has(id))s.again=true;
        }catch(e){
          if(!current(s))return false;
          s.failed.add(id);
          if(e.code==='40001' && !s.recovering){s.recovering=true;s.pull=true;}
          console.warn('[design] cloud write',e.code||e.name);
        }
        changed=true;
      }
      const repeat=s.again;
      s.again=false;
      if(!s.pull && !repeat)break;
    }while(current(s));
    if(!current(s))return false;
    if(s.queue.size){
      clearTimeout(s.retry);
      s.retry=setTimeout(()=>{if(current(s))sync();},30000);
    }
    if(changed && !document.querySelector('#presetChipCard .pc-name:focus,#presetChipCard textarea:focus'))DesignShare.refresh();
    DesignJournal.retry();
    if(changed)DesignJournal.refresh();
    return !s.queue.size && !s.readFailed;
  }
  function sync(fetchRows=true){
    let s;
    try{s=open();}catch(e){console.warn('[design] queue',e.name);return Promise.resolve(false);}
    if(!s || !_sb)return Promise.resolve(false);
    if(fetchRows)s.pull=true;
    if(s.running){
      if(!fetchRows)s.again=true;
      return s.running;
    }
    s.recovering=false;
    s.running=Promise.resolve().then(()=>run(s)).catch(e=>{
      console.warn('[design] sync',e.name);
      return false;
    }).finally(()=>{s.running=null;});
    return s.running;
  }
  function pending(p){
    if(p?.remote)return false;
    return !session || session.user!==owner() || session.queue.has(p.id) || !session.versions.has(p.id);
  }
  function status(p){
    if(!pending(p))return 'Сохранён в облаке';
    return session?.failed.has(p.id) ? 'Сохранён в этом браузере. Повторим отправку в облако.' : 'Сохранение в облаке…';
  }
  function flush(){
    if(currentTech==='design' && activePresetId && _presetDirty)автосохранитьПресет();
  }
  function signOut(){
    try{
      if(currentTech!=='design')return;
      flush();
      clearTimeout(_автосейвТаймер);
      _presetDirty=false;
      закрытьКарточкуЗначка();
      closePresetPanel();
      setActivePreset(null);
      closeContractDataModal();
      DesignShare.leave();
      DesignParams.reset();
      designClearDetails(false);
      designEl('managerName').value='';
      сбросПлатёжногоПлана();
      designEl('designStatus').textContent=designHint;
      designCalc();
    }catch(e){
      console.warn('[design] sign out',e.name);
    }finally{
      clear();
      DesignShare.clear();
    }
  }
  window.addEventListener('online',()=>sync());
  document.addEventListener('change',flush);
  document.addEventListener('focusout',flush);
  window.addEventListener('pagehide',flush);
  document.addEventListener('visibilitychange',()=>{if(document.hidden)flush();});
  return {sync,clear,signOut,pending,status,persist,flush,records:()=>structuredClone(open()?.records||{})};
})();
