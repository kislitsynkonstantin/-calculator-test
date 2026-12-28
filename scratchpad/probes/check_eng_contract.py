"""Engineering contract regression, synthetic data only.
BM_CHROMIUM=/usr/bin/chromium python3 -B scratchpad/probes/check_eng_contract.py
"""
from playwright.sync_api import expect, sync_playwright
import check_shared_lock_btn as fixture


SEED = """async () => {
  await loadSbProfile();
  applyUiStyle('blank', false);
  selectProjectOption(0);
  await new Promise(r=>setTimeout(r,750));
  document.getElementById('contractNumber').value='71452';
  const add = (section,name,price) => getCustomOpts(section).push({
    id:customIdCounter++,name,price,checked:true
  });
  add('interior','Отделка',50000);
  add('engineering','Монтаж водопровода',123456);
  calc();
  const before = ppGetTotal(getPPContracts().find(c=>c.id===1));
  const original = collectState();
  if (идИнженерки()!==null) throw Error('Section 12 still belongs to the main contract');
  contractsConfig.forEach(c=>c.sections=c.sections.filter(k=>k!=='engineering'));
  contractsConfig.push({id:7,name:'Договор 3',
    color:'#137788',sections:[]});
  const empty=getPPContracts().find(c=>c.id===7);
  ppInitContract(empty,0);
  if(empty.payments[0].pct!==50)throw Error('Generic default changed');
  contractsConfig.find(c=>c.id===7).sections.push('engineering');
  contractsNextId=8;
  calc();
  const eng=getPPContracts().find(c=>c.id===7);
  ppInitContract(eng);
  const amounts=()=>getContractVarsKar(7).paymentRows.map(r=>r.amount).join(',');
  if(amounts()!=='80000,43456')throw Error('Default: '+amounts());
  if(eng.payments.some(p=>p.final || p.finalFixed) || ppState[7].hasFinal)throw Error('Unexpected final');
  if(getContractVarsKar(7).paymentRows.map(r=>r.term).join('|')!=='Задаток в день подписания Договора|Оплата перед началом черновых инженерных работ')throw Error('Terms');
  for(const [total,deposit] of [[488500,320000],[1490000,970000],[123455,80000],[123450,80000],[4999,0],[50000,35000],[0,0]]){
    ppInitContract(eng,total);
    if(ppState[7].amounts.join(',')!==[deposit,total-deposit].join(','))throw Error('Rounding '+total);
  }
  ppInitContract(eng);
  ppState[7].amounts=[80246,43210];
  if(ppПланОтстал(eng) || amounts()!=='80246,43210')throw Error('Saved plan changed');
  for(const separate of [false,true]){
    const st={amounts:separate?[30000,12345]:[30000,12345,57655],pcts:[],hasFinal:separate};
    ppПервый(st,100000,32200);
    if(st.amounts[0]!==30000 || st.amounts[1]!==12345 || (separate?st.finalAmt:st.amounts[2])!==57655)throw Error('Middle payment changed');
  }
  ppOnPctBlur(7,0,'65');
  if(amounts()!=='80000,43456')throw Error('Percentage input');
  ppOnAmtBlur(7,0,'72123');
  if(amounts()!=='70000,53456')throw Error('Amount input');
  const legacy={...eng,payments:eng.payments.map((p,i)=>({...p,pct:i?70:30}))};
  ppInitContract(legacy,488500);
  if(ppState[7].amounts.join(',')!=='145000,343500')throw Error('Legacy split changed');
  ppInitContract(eng);
  ppAddStage(7);
  ppState[7].amounts=[80246,33210,10000];
  ppПравкаРуками(7);
  if(amounts()!=='80246,33210,10000'||getContractVarsKar(7).paymentRows[2].term!=='Финальный платёж')throw Error('Custom final');
  ppRemoveStage(7,2);
  ppState[7].amounts=[70000,53456];
  ppПравкаРуками(7);
  if(amounts()!=='70000,53456')throw Error('Manual: '+amounts());
  delete contractsConfig.find(c=>c.id===7).payments;
  ppInitContract(getPPContracts().find(c=>c.id===7));
  if(amounts()!=='80000,43456')throw Error('Reset: '+amounts());
  const state=collectState();
  // Older presets do not have an explicit engineering term.
  delete state.contractData.termDays.eng;
  const preset=(id,shortCode,s)=>({id,shortCode,name:id,state:structuredClone(s),savedAt:new Date().toISOString()});
  saveAllPresets({eng:preset('eng','012345',state), old:preset('old','654321',original)});
  const row={short_code:'314159',author_id:'other',is_public:true,locked:true,
    name:'Общий',state:structuredClone(state),...splitStateToGranular(structuredClone(state))};
  __ТАБЛИЦЫ.preset_links=[row];
  window.audit=[];
  window.terms=[];
  const log=logEvent;
  logEvent=(type,details,options)=>{
    if(type==='contract_term_changed') terms.push(details.rows[0]);
    return log(type,details,options);
  };
  // The server stub changes only its own row. No Realtime echo or client-cache update.
  window.__RPC.update_locked_preset_details=arg=>{
    if(arg.p_code!==row.short_code || arg.p_section!=='req') throw Error('Unexpected write');
    const patch=structuredClone(arg.p_patch);
    audit.push(['write',patch.contractData.termDays.eng]);
    Object.assign(row.requisites,patch);
    return true;
  };
  const from=_sb.from.bind(_sb);
  _sb.from=name=>{
    const q=from(name);
    if(name==='preset_links'){
      const single=q.single.bind(q);
      q.single=()=>{audit.push(['read',row.requisites.contractData.termDays.eng]);return single()};
    }
    return q;
  };
  window.mainBefore=before;
}"""

VALUES = r"""() => {
  const id=идИнженерки();
  const amount=i=>Number(getContractVarsKar(i).contractTotal.replace(/\D/g,''));
  return {id,kind:видДоговора(id), sections:[...printActiveSections],
    windowId:договорОкна(), key:ключСрока(id), total:amount(id),
    plan:ppGetTotal(getPPContracts().find(c=>c.id===id)),
    number:getContractVarsKar(id).contractNumKar,
    mainDelta:mainBefore-amount(1),
    terms:[1,2,id].map(i=>Number(getContractVarsKar(i).termWorkingDays))};
}"""


def check(browser, url, width):
    page = browser.new_page(viewport={"width": width, "height": 900},
                            has_touch=width < 500, service_workers="block")
    page.set_default_timeout(10000)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(url) else r.abort())
    page.add_init_script(fixture.ЗАГЛУШКА + "\n" + fixture.ТАБЛИЦЫ_JS)
    page.goto(url + "index.html", timeout=90000)
    page.wait_for_function("window._sbProfile && !!_sbUser")
    page.evaluate(SEED)
    field = page.locator("#contractTermInput")

    def load(name):
        if name == "shared":
            page.evaluate("""()=>{_sharedPresets=structuredClone(__ТАБЛИЦЫ.preset_links);
                openSharedPreset('314159')}""")
            page.wait_for_function("_activeSharedCode==='314159' && !_идётВосстановление")
        else:
            page.evaluate("id=>loadPreset(id)", name)
            page.wait_for_function("id=>activePresetId===id && !_идётВосстановление", arg=name)

    def show(days):
        page.evaluate("openPrintPreview()")
        picker = page.locator("#previewEntityBtn")
        option = page.locator('#specFlyout').get_by_text('Договор на инженерку', exact=True)
        for control in (picker, page.locator('#contractChevron'), option):
            control.tap() if width < 500 else control.click()
        expect(field).to_be_visible()
        expect(field).to_have_value(str(days))
        values = page.evaluate(VALUES)
        assert values == dict(id=7, kind="eng", sections=["engineering"], windowId=7,
                              key="eng", total=123456, plan=123456, mainDelta=123456,
                              number="71452-ИНЖ",
                              terms=[90, 50, days]), values

    def change(days):
        page.evaluate("terms.length=0")
        field.fill(str(days))
        field.press("Tab")
        rows = page.evaluate("terms")
        assert len(rows) == 1 and "инженер" in rows[0]["k"].lower(), rows
        assert rows[0]["a"] == "50 раб. дн." and rows[0]["b"] == f"{days} раб. дн.", rows
        assert page.evaluate(VALUES)["terms"] == [90, 50, days]
        page.evaluate("closePrintPreview()")

    load("eng")
    show(50)
    change(75)
    page.wait_for_function("loadAllPresets().eng.state.contractData.termDays.eng===75")
    load("old")
    assert page.evaluate("идИнженерки()===null && getContractForSection('engineering').id===1")
    page.evaluate("openPrintPreview()")
    page.locator("#previewEntityBtn").click()
    assert page.evaluate("!printableContracts().some(id=>видДоговора(id)==='eng')")
    page.evaluate("closePrintPreview()")
    load("eng")
    show(75)
    page.evaluate("closePrintPreview()")
    load("shared")
    show(50)
    page.evaluate("audit.length=0")
    change(82)
    page.wait_for_function("_sharedPresets.find(x=>x.short_code==='314159')?.requisites.contractData.termDays.eng===82")
    audit = page.evaluate("audit")
    assert ["write", 82] in audit and ["read", 82] in audit[audit.index(["write", 82])+1:], audit
    load("eng")
    show(75)
    page.evaluate("closePrintPreview()")
    load("shared")
    show(82)
    assert not errors, errors
    print(width, "engineering OK", audit, flush=True)
    page.close()


if __name__ == "__main__":
    server, port = fixture.сервер()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=fixture.хром())
            for width in [1440, 390]:
                check(browser, f"http://127.0.0.1:{port}/", width)
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
