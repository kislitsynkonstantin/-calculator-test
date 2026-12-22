"""Допуск к договорным документам в командах чата. База и вывод PDF имитируются."""
import check_chat_mentions as m
from playwright.sync_api import sync_playwright

TEST = """async () => {
 const assert=(ok,label)=>{if(!ok)throw Error(label)};
 const o=пресетКарточки(), code=String(o.код);
 const print=отпечатокСостава(составДляСогласования());
 const approved={state:'approved',approved_print:print,code};
 let row=null, fault=false, built=[], revoke=false;
 const orig=_sb.from.bind(_sb);
 _sb.from=table=>table!=='preset_approvals'?orig(table):({
   select(){return this},eq(k,v){assert(k==='code' && v===code,'code');return this},
   async maybeSingle(){return {data:row,error:fault?{message:'offline'}:null}}
 });
 _согласование={код:code,строка:approved,шлём:false,когда:Date.now()};
 подготовитьКартинкиТона=async()=>{};
 htmlДокументаКомплекта=async k=>{built.push(k);return '<html>test</html>'};
 const blob=()=>new Blob(['dummy']);
 pdfДокумента=async()=>{if(revoke)row=null;return blob()};
 pdfЗаключения=тзDocx=async()=>blob();
 const run=k=>результатКоманды('/'+k,o,()=>{},()=>{});
 async function blocked(k) {
   try {await run(k)} catch(e) {assert(/согласова|согласуйте|подписания/.test(e.message),k+' '+e.message);return}
   throw Error('unexpected access '+k)
 }
 for(const role of ['manager','editor','specialist','admin']){
   _sbProfile.role=role;
   for(const state of [null,{...approved,state:'pending'},{...approved,state:'returned'},{...approved,approved_print:'changed'}]){
     row=state;built=[];
     for(const k of ['договор','правила','согласие','ордер','заключение'])await blocked(k);
     assert(!built.length,'generated restricted file');
     assert((await run('документы')).body.includes('После согласования'),'listing');
     for(const k of ['комплект','комплект без тз']){
       built=[];const result=await run(k);
       assert(built.includes('appx')&&built.some(x=>x.startsWith('spec'))&&built.every(x=>x.startsWith('spec')||x==='appx'),role+k);
       assert(!result.допуск && result.body.includes('Не включено'),k)
     }
   }
   row=approved;
   for(const k of ['договор','правила','согласие','комплект без тз']){
     const result=await run(k);
     assert(result.допуск.отпечаток===print&&result.файлы.length,role+' '+k)
   }
 }
 fault=true;await blocked('договор');fault=false;
 row=approved;revoke=true;await blocked('правила');
 const msg={code,id:'probe',attachments:[],__допуск:{отпечаток:print}};
 await дослатьВЧат(msg);assert(msg.__сбой?.includes('согласуйте'),'retry');
 const n=чатТекущий().length,field=document.getElementById('pcChatText');
 field.value='/договор';field.dispatchEvent(new Event('input'));
 await отправитьВЧат();
 assert(field.value==='/договор'&&чатТекущий().length===n,'unexpected chat message');
 return 'OK';
}"""

if __name__ == '__main__':
    server, port = m.м.сервер()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=m.м.хром(), args=['--no-sandbox'])
            browser_ctx = browser.new_context(viewport={"width":390,"height":844})
            browser.new_page = lambda **kw: browser_ctx.new_page()
            browser_ctx.route('**/*',lambda r:r.continue_() if r.request.url.startswith('http://127.0.0.1') else r.abort())
            page, errors = m.ч.начать(browser,port,390,844,True)
            page.evaluate(m.ДАННЫЕ,page.evaluate('пресетКарточки().код'))
            m.ч.открыть(page)
            m.ч.вкладка(page,'m')
            page.wait_for_timeout(550)
            print(page.evaluate(TEST))
            assert not errors, errors
            browser.close()
    finally:
        server.shutdown()
