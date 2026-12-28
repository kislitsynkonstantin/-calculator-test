#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Только активный администратор может отозвать публикацию до подписания."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import check_shared_lock_btn as л
from playwright.sync_api import sync_playwright

НАХОДКИ = []


def плохо(т):
    НАХОДКИ.append(т)


СЦЕНАРИЙ = """async () => {
  const ждать = мс => new Promise(r => setTimeout(r, мс));
  window.__RPC = window.__RPC || {};
  const вызовы = [];
  window.__RPC.admin_unpublish_preset = а => { вызовы.push(а.p_code); return true; };
  const тосты = []; window.showToast = т => { тосты.push(String(т)); };
  await loadSbProfile();
  const я = _sbUser.id;
  const с = (код, имя, свой) => ({ short_code: код, name: имя, author_name: свой ? 'Проба' : 'Максим Григорьев',
    author_id: свой ? я : 'u-другой', is_public: true, visibility: 'public', locked: false,
    created_at: '2026-09-02T10:05:00Z', updated_at: '2026-09-02T10:05:00Z',
    state: { project: { name: 'Проба дом 8×8' }, thickness: 1, totalNum: 8017902, tech: 'frame' } });
  window.__ТАБЛИЦЫ.preset_approvals = [
    { code: '611111', state: 'pending' }, { code:'644444', state:'returned' }, { code: '622222', state: 'approved' }, { code: '633333', state: 'approved', signed_at:'2026-09-02T10:00:00Z' }];
  openPresetPanel();
  setSharedFilter('all');
  _sharedPresets.length = 0;
  _sharedPresets.push(с('600000', 'Свой без согласования', true), с('611111', 'Свой ждёт согласования', true),
    с('644444','Вернули',true), с('622222', 'Свой согласован', true), с('633333', 'Свой подписан', true), с('700000', 'Чужой', false));
  _общиеЗагружены = true;
  _presetTab = 'shared';
  ['my','shared','search'].forEach(t => { document.getElementById('ptab-' + t)?.classList.toggle('ptab-active', t === 'shared');
    const c = document.getElementById('ptab-content-' + t); if (c) c.style.display = t === 'shared' ? 'flex' : 'none'; });
  _доска.строки = window.__ТАБЛИЦЫ.preset_approvals;
  renderSharedList(); await ждать(600);
  const карты = Object.fromEntries([...document.querySelectorAll('#sharedPresetList .shared-pcard')].map(к => {
    const о = к.querySelector('.btn-retract');
    return [к.dataset.scode, { скачать: !!к.querySelector('[onclick*="downloadSharedPreset"], [aria-label*="Скачать"]'),
      отозвать: !!о, бледная: о ? о.getAttribute('aria-disabled') === 'true' : null, прозрачность: о ? +getComputedStyle(о).opacity : null }];
  }));
  const нажать = async код => { тосты.length = 0; const о = document.querySelector('#sharedPresetList .shared-pcard[data-scode="' + код + '"] .btn-retract');
    if (о) throw Error('list revoke'); retractPreset(код); await ждать(250);
    const д = document.getElementById('confirmDialog'), окно = !!(д && д.classList.contains('show'));
    if (окно) document.getElementById('confirmDialogCancel').click();
    await ждать(100); return { окно, тост: тосты.slice(-1)[0] || '' }; };
  const без = await нажать('600000');
  const нажатия = {};
  for (const код of ['611111', '622222', '633333', '644444', '700000']) нажатия[код] = await нажать(код);
  // Проверяем «Мои» и «Общие» отдельно.
  const все = loadAllPresets();
  все['p-проба-сг'] = { id: 'p-проба-сг', name: 'Мой с согласованием', publishedAs: 'user', shortCode: '611111', savedAt: '2026-09-02T10:05:00Z',
    state: { project: { name: 'Проба дом 8×8' }, thickness: 1, totalNum: 8017902 } };
  saveAllPresets(все); renderPresetList(); await ждать(300);
  const мой = document.querySelector('#presetList [data-pid="p-проба-сг"] .pcard-retract');
  // Мини-окно: меню «Снять с публикации».
  const доступ = () => менюОтзыва({вид:'pub'}) && менюОтзыва({вид:'other',sp:{is_public:true}});
  if (мой || !document.querySelector('#presetList [data-pid="p-проба-сг"]') || !доступ() || менюОтзыва({вид:'other',sp:{is_public:false}})) throw Error('admin menu');
  if (!без.окно || !Object.entries(нажатия).every(([k,v])=>v.окно===(k!=='633333')) || вызовы.length) throw Error('confirmation');
  if (менюОтзыва({вид:'pub',код:'633333'}) || кнопкаПубликации({publishedAs:'user'}) || !кнопкаПубликации({id:'draft'})) throw Error('signed menu');
  await снятьСПубликации('633333');
  if (вызовы.length) throw Error('signed RPC');
  for(const role of ['manager','editor','specialist','admin']){
    Object.assign(_sbProfile,{role,is_active:role!=='admin'});
    renderSharedList(); renderPresetList();
    if (доступ() || document.querySelector('#sharedPresetList .btn-retract,#presetList .pcard-retract')) throw Error(role);
    retractPreset('611111');
    await снятьСПубликации('611111');
    if (вызовы.length || document.querySelector('#confirmDialog.show')) throw Error('denied '+role);
  }
  delete _sbProfile.is_active;
  if (можноОтозвать()) throw Error('missing status');
  Object.assign(_sbProfile,{role:'admin',is_active:true});
  renderSharedList(); renderPresetList();
  retractPreset('700000');
  document.querySelector('#confirmDialogOk').click();
  await ждать(400);
  if(вызовы.join()!=='700000'||_sharedPresets.find(x=>x.short_code==='700000')?.is_public) throw Error('wrong target');
  return { карты };
}"""


def главная():
    с, порт = л.сервер()
    try:
        with sync_playwright() as pw:
            бр = pw.chromium.launch(executable_path=л.хром(), args=["--no-sandbox"])
            for ш, в in ((390, 844), (1440, 900)):
                н = f"[{ш}]"
                стр = бр.new_page(viewport={"width": ш, "height": в})
                ош = []
                стр.on("pageerror", lambda e: ош.append(str(e)))
                стр.route("**/*", lambda r: r.continue_() if r.request.url.startswith(f"http://127.0.0.1:{порт}/") else r.abort())
                стр.add_init_script(л.ЗАГЛУШКА + "\n" + л.ТАБЛИЦЫ_JS)
                стр.goto(f"http://127.0.0.1:{порт}/index.html", wait_until="load"); стр.wait_for_function("window._sbProfile && !!_sbUser")
                стр.evaluate("() => { const б = document.getElementById('pricingErrorScreen'); if (б) б.style.display = 'none'; }")
                р = стр.evaluate(СЦЕНАРИЙ)
                к = р["карты"]
                for код, д in к.items():
                    if д["скачать"]:
                        плохо(f"{н} {код}: на общей карточке есть «Скачать»")
                assert len(к)==6 and not any(x['отозвать'] for x in к.values()), к
                стр.screenshot(path=str(pathlib.Path("/tmp") / f"retract-approval-{ш}.png"))
                for о in [о for о in ош if "supabase.co" not in о][:3]:
                    плохо(f"{н} ошибка страницы: {о[:160]}")
                стр.close()
            бр.close()
    finally:
        с.shutdown()
    if НАХОДКИ:
        print("НАХОДКИ:")
        for т in НАХОДКИ:
            print("  ✗", т)
        raise SystemExit(1)
    print("OK: admin only, own and shared excluding signed, confirmation, 390 and 1440")


if __name__ == "__main__":
    главная()
