"""Chat contract routing, local browser fixtures only. PDF rendering and delivery are stubbed.
BM_CHROMIUM=/usr/bin/chromium python3 -B scratchpad/probes/check_eng_chat.py
"""
from playwright.sync_api import sync_playwright
import check_chat_mentions as fixture


TEST = """async () => {
  const check=(ok,what)=>{if(!ok)throw Error(what)};
  const preset=пресетКарточки(), code=String(preset.код);
  const input=document.getElementById('pcChatText');
  const commands=value=>{
    input.value=value; выборКоманды(input);
    return [...document.querySelectorAll('#pcCommands [data-cmd]')].map(el=>el.dataset.cmd)
  };
  const run=k=>результатКоманды('/'+k,preset,()=>{},()=>{});
  async function blocked(k,re) {
    try {await run(k)} catch(e) {check(re.test(e.message), k+': '+e.message); return}
    throw Error('unexpected command access '+k)
  }
  const engine=d=>d.к==='contract-eng';
  const docs=()=>документыКомплекта({закрыт:false}).filter(engine);
  check(идИнженерки()===null&&!docs().length,'initial availability');
  check(!commands('/').includes('инженерка')&&!commands('/договор').includes('договор инженерка'),'hidden commands');
  await blocked('инженерка',/Выбери команду/);
  getCustomOpts('engineering').push({id:customIdCounter++,name:'Монтаж водопровода',price:123456,checked:true});
  contractsConfig.forEach(c=>c.sections=c.sections.filter(k=>k!=='engineering'));
  const entry={id:7,name:'Инженерные коммуникации',code:'ИНЖ',sections:['engineering'],color:'#137788'};
  contractsConfig.push(entry);
  calc();
  check(идИнженерки()===7,'id not equal to position');
  check(commands('/').includes('инженерка')&&commands('/договор').includes('договор инженерка'),'available commands');
  const doc=docs()[0];
  check(docs().length===1&&doc.идИнж===7&&doc.имя==='Договор на инженерку','package choice');
  check(!документыКомплекта({закрыт:true}).find(engine).можно,'package approval gate');
  const actual=htmlДокументаКомплекта, vars=getContractVarsKar, seen=[];
  getContractVarsKar=id=>{seen.push(id); return vars(id)};
  htmlДокументаКомплекта=(key,id)=>key==='contract-eng'?actual(key,id):'<html>fixture</html>';
  подготовитьКартинкиТона=async()=>{};
  pdfДокумента=async()=>new Blob(['test']);
  let approval=null, queued;
  const orig=_sb.from.bind(_sb);
  _sb.from=t=>t!=='preset_approvals'?orig(t):({
    select(){return this},eq(k,v){check(v===code,'wrong code');return this},
    async maybeSingle(){return {data:approval,error:null}}
  });
  await blocked('договор инженерка',/согласу/);
  check(!seen.length,'no PDF before approval');
  approval={code,state:'approved',approved_print:отпечатокСостава(составДляСогласования())};
  _согласование={код:code,строка:approval,шлём:false,когда:Date.now()};
  _sbProfile.role='manager';
  check((await run('документы')).body.includes(doc.имя),'document list');
  for(const cmd of ['инженерка','договор инженерка','договор','комплект без тз','комплект']){
    seen.length=0;
    const result=await run(cmd);
    check(result.допуск&&seen.includes(7)&&result.файлы.filter(f=>f.name.includes(doc.имя)).length===1,cmd);
  }
  поставитьВОчередьЧата=s=>queued=s;
  await отправитьКомплектВЧат(approval);
  check(queued?.attachments.filter(f=>f.name.includes('инженерку')).length===1,'signed package');
  entry.id=9;
  check(идИнженерки()===9&&docs()[0]?.идИнж===9,'id recomputed');
  check(!await actual(doc.к,doc.идИнж),'stale selection');
  const saved=contractsConfig;
  for(const id of [1,2,3]){
    contractsConfig=[...saved.filter(c=>c.id!==id && c!==entry),{...entry,id}];
    const full=документыКомплекта({закрыт:false});
    check(full.filter(engine).length===1&&!full.some(d=>d.к==='contract-'+id),'duplicate id '+id);
    check(!await actual('contract-'+id),'ambiguous numeric id '+id);
  }
  contractsConfig=saved.filter(c=>c!==entry);
  check(!docs().length&&!commands('/').includes('инженерка'),'command removed');
  await blocked('договор инженерка',/Выбери команду/);
  return 'OK: commands, approval, package, signed package, contract 7 -> 9, no 1/2/3 duplicates, absent';
}"""


if __name__ == '__main__':
    server, port = fixture.м.сервер()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=fixture.м.хром(), args=['--no-sandbox'])
            browser.on('context', lambda ctx: ctx.route('**/*', lambda route:
                route.continue_() if route.request.url.startswith(f'http://127.0.0.1:{port}/') else route.abort()))
            page, errors = fixture.ч.начать(browser,port,390,844,True)
            page.evaluate(fixture.ДАННЫЕ,page.evaluate('пресетКарточки().код'))
            fixture.ч.открыть(page)
            fixture.ч.вкладка(page,'m')
            page.wait_for_timeout(550)
            print(page.evaluate(TEST))
            assert not errors, errors
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
