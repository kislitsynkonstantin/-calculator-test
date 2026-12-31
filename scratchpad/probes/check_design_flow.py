"""Офлайн-проверка проектирования на вымышленных данных, без запросов в базу."""
import os
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright
from check_shared_lock_btn import ЗАГЛУШКА, ТАБЛИЦЫ_JS

ROOT = Path(__file__).resolve().parents[2]
ORIGIN = 'https://test.calculator.baniamsk.ru/'


def serve(route):
    path = ROOT / (urlparse(route.request.url).path.lstrip('/') or 'index.html')
    if route.request.url.startswith(ORIGIN) and path.resolve().is_relative_to(ROOT) and path.is_file():
        return route.fulfill(path=path)
    return route.abort()


def check_contact_editor(p, key, contact):
    def check_save_button():
        initial = p.viewport_size
        for width in (1440, 834, 390, 320):
            p.set_viewport_size({'width': width, 'height': 844})
            bounds = p.locator('#dcForm [type=submit]').evaluate('''button => {
                const box = button.getBoundingClientRect(), footer = button.closest('footer');
                const text = document.createRange();
                text.selectNodeContents(button);
                return [box.width - text.getBoundingClientRect().width, box.height,
                        footer.getBoundingClientRect().right - box.right, box.bottom];
            }''')
            padding, height, gap, bottom = bounds
            assert 20 <= padding <= 48 and height >= 44 and abs(gap) < 1 and bottom <= 844, (width, bounds)
        p.set_viewport_size(initial)

    # Изменение справочника не должно менять открытый расчёт и связанный пресет.
    original = p.evaluate('key => designRecords()[key].state', key)
    expected = dict(clientName='Пример Елена Павловна', cdPhone='+7 000 123 45 67',
                    cdEmail='test@example.org', cdRegAddress='123456, ул. Примерная, д. 1',
                    cdBirthDate='1994-08-06', cdPassport='0000 123456', cdPassportDate='2020-08-21',
                    cdPassportCode='000-001', cdPassportIssuer='ОВД района Примерный')
    current = lambda: p.evaluate('keys => keys.map(k => document.getElementById(k).value)', list(expected))
    before = current()
    p.click('#dcBook')
    p.click('#dcAdd')
    check_save_button()
    assert p.evaluate('Array.from(new FormData(dcForm).values())') == [''] * 9
    p.click('#dcBack')
    p.click('.dc-person')
    p.click('#dcEdit')
    check_save_button()
    p.evaluate("""() => {
        window.restoreScan = [распознатьПаспорт, файлыВЧатПресета];
        window.scanSent = false;
        window.файлыВЧатПресета = () => {window.scanSent = true};
        window.распознатьПаспорт = async () => ({фио:'Пример Елена Павловна',рождение:'1994-08-06',
            серия:'0000',номер:'123456',выдан:'2020-08-21',код:'000-001',кем:'ОВД района Примерный'});
    }""")
    with p.expect_file_chooser() as chooser:
        p.click('#dcScan')
    chooser.value.set_files({'name':'sample.png','mimeType':'image/png','buffer':b'fixture'})
    p.wait_for_function("dcError.textContent.includes('Сверьте')")
    assert not p.evaluate('window.scanSent')
    p.evaluate('() => { [распознатьПаспорт, файлыВЧатПресета] = window.restoreScan }')
    p.fill('#dcRegAddress', expected['cdRegAddress'])
    p.fill('#dcPassport', '0000123456')
    p.fill('#dcPassportCode', '000001')
    p.click('#dcForm [type=submit]')
    p.click('#dcEdit')
    p.fill('#dcRegAddress', 'Отмена')
    p.click('#dcBack')
    p.click('#dcClose')
    p.click('#dcAttached')
    p.click('#dcEdit')
    assert p.evaluate('Object.fromEntries(new FormData(dcForm))') == expected
    assert current() == before
    assert p.evaluate('key => designRecords()[key].state', key) == original
    p.click('#dcBack')
    p.click('#dcChoose')
    assert current() == list(expected.values())
    assert p.evaluate('DesignContacts.snapshot()') == contact
    assert p.evaluate('key => designRecords()[key].state', key) == original


def check_design_scope(p):
    def choose(field, index):
        p.click('#'+field)
        p.click('#'+field+str(index))

    # v2.5 #93. Ниже прежнего порога 64 м² проверяем именно автоматические ставки.
    p.fill('#dpArea', '42')

    def check_rate(rate):
        assert ''.join(p.input_value('#dpRate').split()) == str(rate)
        assert ''.join(p.input_value('#dpAmount').split()) == str(rate * 42)
        assert p.evaluate('designPrice()') == rate * 42
        assert p.evaluate('ppState[1].amounts') == [rate * 21, rate * 42 // 4, rate * 42 // 4]
        assert p.evaluate('designPlanBalanced()')

    p.click('#dpAuto')
    check_rate(2500)
    # У бруса разбрусовка входит в стоимость конструктивного раздела.
    p.uncheck('#dpSection2 input')
    check_rate(2500)
    p.check('#dpSection2 input')
    check_rate(2500)
    choose('dpTechnology', 1)  # Каркас
    check_rate(2500)
    choose('dpKind', 2)
    check_rate(500)
    p.check('#dpSection3 input')
    check_rate(1000)
    p.uncheck('#dpSection1 input')
    check_rate(500)  # Только сети
    p.check('#dpSection4 input')
    check_rate(1000)
    p.uncheck('#dpSection3 input')
    check_rate(500)  # Только электрика
    choose('dpKind', 0)
    check_rate(600)
    sketch = p.locator('#dpSketch')
    assert p.locator('#dpParts .dp-part:visible').count() == 1
    items = sketch.locator('li:visible').all_text_contents()
    assert len(items) == 6 and 'ЭП · 6' in sketch.inner_text()
    assert p.locator('#dpSteps [data-stage=sketch]').is_visible()
    p.fill('#dpRate', '3000')
    p.fill('#dpSteps [data-stage=sketch]', '12')
    p.locator('#dpSteps [data-stage=sketch]').blur()
    saved = p.evaluate('designSnapshot()')
    assert saved['design']['selected'] == [] and saved['totalNum'] == 126000
    sketch.locator('button').click()
    assert not sketch.locator('ul').is_visible()
    sketch.locator('button').press('Enter')
    assert sketch.locator('li:visible').all_text_contents() == items
    assert p.evaluate('DesignParams.snapshot()') == saved['design']

    choose('dpKind', 1)
    check_rate(1000)
    assert not sketch.is_visible() and p.evaluate('DesignParams.snapshot().selected') == [0]
    assert p.locator('#dpParts .dp-part:visible').count() == 4
    p.click('#dpSection0 button')
    architectural = p.locator('#dpSection0 li:visible').all_text_contents()
    extras = {'План кровли', 'Послойный состав конструкций (пироги)', 'Экспликация окон',
              'Спецификация применяемых отделочных материалов'}
    assert len(architectural) == 10 and 'АР · 10' in p.inner_text('#dpSection0')
    assert extras == set(architectural) - set(items)
    assert items == [line for line in architectural if line not in extras]
    p.click('#dpExpand')
    assert p.locator('#dpParts ul:visible').count() == 4
    p.click('#dpExpand')
    assert not p.locator('#dpParts ul:visible').count()
    p.evaluate('s => designRestore(s)', saved)
    assert sketch.locator('li:visible').all_text_contents() == items
    assert p.evaluate('DesignParams.snapshot()') == saved['design']
    assert p.evaluate('designPrice()') == saved['totalNum']


def run(p):
    errors = []
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.route('**/*', serve)
    p.add_init_script(ЗАГЛУШКА + '\n' + ТАБЛИЦЫ_JS)
    p.set_default_timeout(10000)
    def login():
        p.goto(ORIGIN, timeout=35000)
        p.wait_for_function('!!window._sbProfile && !!_sbUser')
        p.wait_for_timeout(900)
        p.evaluate("Object.assign(window._sbProfile,{role:'manager',is_active:true})")
        p.evaluate('''() => {
            const rpc = _sb.rpc.bind(_sb);
            _sb.rpc = (m,a) => m === 'save_design_private' ? Promise.resolve({error:{code:'offline'}}) : rpc(m,a);
        }''')
        p.evaluate("applyUiStyle('blank',false)")
    login()
    p.click('#techSelectTrigger')
    p.click('[data-tech=design]')
    p.wait_for_selector('#dpArea')
    assert not p.locator('#dpBuilding').count() and p.is_visible('#dpOther')
    for building, old_name, name in [('Дом','Скрытое имя','Дом'), ('Другое','Мастерская','Мастерская'), ('Баня','','Баня')]:
        p.evaluate('''([building, other]) => DesignParams.restore({...DesignParams.snapshot(), building, other})''',
                   [building, old_name])
        assert p.input_value('#dpOther') == name and p.evaluate('designPrice()') == 160000
        assert p.evaluate('DesignParams.snapshot().building') == building
    p.fill('#dpOther', 'Летняя кухня')
    assert p.evaluate('designTitle()').startswith('Летняя кухня · ')
    assert p.locator('#dpOther').evaluate('n=>getComputedStyle(n).outlineStyle') == 'none'
    assert p.evaluate('designPrice()') == 160000
    chip = p.locator('#presetChip .pc-body')
    card = p.locator('#presetChipCard')
    assert chip.is_visible() and chip.inner_text() == 'Не сохранён'
    chip.click()
    card.locator('[data-act=later]').click()
    assert p.evaluate('_напоминаниеСнято && _позжеДо-Date.now()>175000')
    p.fill('#dpArea', '68')
    assert p.evaluate("_значокРежим === '' && !activePresetId")
    p.evaluate('_позжеДо=Date.now()-1')
    p.keyboard.press('Shift')
    assert card.is_visible() and card.locator('[data-act=save]').is_visible()
    card.locator('[data-act=save]').click()
    p.fill('#pcName', 'Проект в Истре')
    p.press('#pcName', 'Enter')
    draft = p.evaluate('activePresetId')
    code = p.evaluate('designRecords()[activePresetId].localCode')
    assert code.isdigit() and len(code) == 6
    assert draft and chip.inner_text() == 'Мой пресет'
    assert p.evaluate('!designReady(designRecords()[activePresetId].state)')
    p.fill('#dpArea', '64')
    chip.click()
    p.wait_for_function("presetChipCard.innerText.includes('в этом браузере')")
    assert 'Проект в Истре' in card.inner_text() and 'в этом браузере' in card.inner_text()
    assert not card.locator('[data-act=design-save]').count()
    assert not p.is_visible('#dpSave')
    card.locator('[data-act=close]').click()
    assert p.evaluate('activePresetId') == draft
    assert p.evaluate('Object.keys(designRecords()).length===1 && designRecords()[activePresetId].state.totalNum===160000')
    assert p.evaluate('!_пресеты[activePresetId] && !_очередь()[activePresetId]')
    # Локальный код копируется без ссылки. Старый пресет получает свой номер ровно один раз.
    assert p.evaluate("""code => {
        const records = designRecords(), d = records[activePresetId];
        if (d.localCode !== code || d.shortCode || d.sharedId || buildMyPresetCopyText(d.id,code) !== code) return false;
        const old = {...d, id:'preset_legacy'};
        delete old.localCode;
        localStorage.setItem(designKey(), JSON.stringify({[old.id]:old}));
        DesignCloud.clear();
        const added = designRecords()[old.id], again = designRecords()[old.id];
        designRemove(old.id);
        return added.localCode.length === 6 && added.localCode !== code && added.localCode === again.localCode &&
               added.savedAt === old.savedAt && JSON.stringify(added.state) === JSON.stringify(old.state);
    }""", code)
    p.evaluate("""async code => {
        document.getElementById('codeSearchInput').value = code.slice(0,3)+' '+code.slice(3);
        await renderCodeList();
    }""", code)
    footer = p.locator('#codePresetList .pcard-code-row')
    assert footer.locator('.pst.loc').count() == 1 and footer.locator('.btn-copy-link').count() == 1
    assert footer.locator('.pcard-code-value').text_content() == code[:3] + ' ' + code[3:]
    # Проверяем саму кнопку, оба поиска и ввод неизвестного номера без обращения к серверу.
    assert p.evaluate("""async code => {
        const clip = navigator.clipboard, write = clip.writeText, fetchCode = fetchPrivatePresetByCode;
        const field = document.getElementById('codeSearchInput');
        const query = document.getElementById('presetSearchInput');
        let copied = '', redirected = false;
        try {
            clip.writeText = async text => {copied = text};
            document.querySelector('#codePresetList .btn-copy-link').click();
            query.value = code.slice(0,4);
            renderPresetList();
            const found = document.querySelector('#presetList [data-pid="'+activePresetId+'"]');
            fetchPrivatePresetByCode = async () => {redirected = true; return null};
            await renderCodeList();
            if (redirected || !found || copied !== code) return false;
            field.value = '000000';
            await renderCodeList();
            return redirected && document.querySelector('#codePresetList .preset-empty') !== null;
        } finally {
            field.value = query.value = '';
            clip.writeText = write;
            fetchPrivatePresetByCode = fetchCode;
        }
    }""", code)
    # Цена за м² — отдельная ставка. Значение, вычисленное из итога, не активирует её.
    rate = p.locator('#dpRate')
    assert ''.join(rate.input_value().split()) == '2500'
    rate.fill('4 312,50')
    assert p.evaluate('''() => {
        const [active, other] = [...document.querySelectorAll('.dp-price')].map(n => getComputedStyle(n));
        return active.borderBottomColor !== other.borderBottomColor && active.boxShadow !== 'none';
    }''')
    rate.blur()
    assert p.evaluate('designPrice()') == 276000
    assert p.evaluate('invoiceModel().total') == 138000
    # Сверяем всю строку с последним разделом, а не только два числовых поля.
    for width in (1440, 834, 768, 320, 390):
        p.set_viewport_size({'width': width, 'height': 844})
        boxes = p.locator('.dp-price input').evaluate_all('''inputs => inputs.map(input => {
            const r = input.getBoundingClientRect();
            const row = input.closest('.dp-price'), bounds = row.getBoundingClientRect();
            const ref = document.getElementById('dpSection4').getBoundingClientRect();
            if (Math.abs(bounds.left-ref.left) > .5 || Math.abs(bounds.right-ref.right) > .5 ||
                getComputedStyle(row).borderBottomStyle !== 'solid' ||
                getComputedStyle(row, '::before').content !== 'none' ||
                getComputedStyle(input).borderBottomWidth !== '0px') throw Error('Линия цены');
            return [r.left, r.right, r.height];
        })''')
        assert len(boxes) == 2 and boxes[0][2] >= 44, (width, boxes)
        assert all(abs(a-b) < 0.5 for a,b in zip(*boxes)), (width, boxes)
    p.evaluate('designSyncPlan([40,35,25])')
    p.fill('#dpArea', '')
    p.fill('#dpArea', '80')
    assert p.evaluate('ppState[1].amounts') == [138000,120750,86250]
    p.evaluate('автосохранитьПресет()')
    login()
    p.evaluate('id=>loadPreset(id)', draft)
    assert p.input_value('#dpOther') == 'Летняя кухня'
    assert p.evaluate('designRecords()[activePresetId].localCode') == code
    assert ''.join(rate.input_value().split()) == '4312,5'
    p.fill('#dpArea', '75,5')
    assert p.evaluate('designPrice()') == 325594
    assert p.evaluate('designPlanBalanced()')
    rate.fill('0')
    assert rate.get_attribute('aria-invalid') == 'true'
    rate.blur()
    assert p.evaluate('designPrice()') == 325594
    p.fill('#dpAmount', '302000')
    assert ''.join(rate.input_value().split()) == '4000'
    assert p.evaluate('DesignParams.snapshot().rateKop === null')
    p.click('#dpAuto')
    assert p.evaluate('designPrice()') == 188750
    p.fill('#dpArea', '42')
    assert ''.join(rate.input_value().split()) == '2500'
    assert p.evaluate('designPrice()') == 105000
    rate.fill('4250.25')
    rate.blur()
    assert p.evaluate('designPrice()') == 178511
    check_design_scope(p)
    p.evaluate('designReset({})')
    # Прежняя автоматическая цена и доли платежей должны пережить открытие пресета.
    p.evaluate('''() => {
        const old = designSnapshot();
        old.totalNum = 220000;
        Object.assign(old.ppState[1], {база:220000, amounts:[110000,55000,55000]});
        designRestore(old);
    }''')
    assert p.evaluate('designPrice()') == 220000
    assert p.evaluate('ppState[1].amounts') == [110000,55000,55000]
    p.click('#dpAuto')
    assert p.evaluate('designPrice()') == 160000
    assert p.evaluate('ppState[1].amounts') == [80000,40000,40000]
    p.evaluate('designReset({})')
    assert chip.inner_text() == 'Не сохранён'
    assert not p.is_visible('#dcAttached')
    assert 'radial-gradient' in p.evaluate("getComputedStyle(document.getElementById('dcBook')).backgroundImage")
    p.click('#dcBook')
    assert p.locator('#dcClose').bounding_box()['width'] == 28
    search = p.locator('#dcSearch')
    p.locator('#dcClose').focus()
    normal = search.evaluate('n=>getComputedStyle(n.parentElement).borderBottomColor')
    p.keyboard.press('Tab')
    assert search.evaluate("n=>document.activeElement===n && getComputedStyle(n).outlineStyle==='none'")
    p.keyboard.type('Test')
    assert search.evaluate('''n => {
        const s=getComputedStyle(n), line=getComputedStyle(n.parentElement);
        return [s.outlineStyle, s.boxShadow, s.borderBottomWidth, line.borderBottomWidth];
    }''') == ['none', 'none', '0px', '1px']
    assert normal != search.evaluate('n=>getComputedStyle(n.parentElement).borderBottomColor')
    search.fill('')
    p.keyboard.press('Shift+Tab')
    assert normal == search.evaluate('n=>getComputedStyle(n.parentElement).borderBottomColor')
    p.click('#dcClose')
    p.fill('#dpArea', '65')
    assert p.evaluate('ppState[1].amounts') == [81250, 40625, 40625]
    p.fill('#dpAmount', '310000')
    p.locator('#dpAmount').blur()
    assert p.evaluate('designPrice()') == 310000
    p.click('#dpAuto')
    assert p.evaluate('designPrice()') == 162500
    p.fill('#dpSteps input[data-stage=ar]', '18')
    p.fill('#contractDate', '2026-12-06')
    p.click('#btnContractData')
    p.fill('#dcClient', 'Тестовый Клиент')
    p.fill('#cdPhone', '70001234567')
    p.fill('#cdEmail', 'test@example.org')
    p.fill('#designNum', '12345678')
    p.locator('#designNum').blur()
    assert not p.locator('#designDate').count()
    assert p.input_value('#designNum') == '12345678-ПР'
    assert p.input_value('#contractDate') == '2026-12-06'
    # Проверяем обе кромки кнопки после прокрутки, а не только при открытии.
    for width, height in ((1440,1080),(834,1112),(320,740),(390,844)):
        p.set_viewport_size({'width':width, 'height':height})
        p.locator('#cdPassportBtn').click(trial=True)
        for offset in (0, 25, 10000):
            result = p.evaluate('''offset => {
                const scroll = document.querySelector('#contractDataOverlay .cd-scroll');
                scroll.scrollTop = offset;
                const b = document.querySelector('#cdPassportBtn');
                const box = b.getBoundingClientRect();
                const edge = document.querySelector('#contractDataOverlay .ovl-head').getBoundingClientRect().bottom;
                return box.top - edge >= 12 && box.bottom + 4 <= scroll.getBoundingClientRect().top &&
                    [box.top + 1, box.bottom - 1].every(y => b.contains(document.elementFromPoint(box.x + box.width/2, y))) &&
                    scroll.scrollWidth <= scroll.clientWidth + 1;
            }''', offset)
            assert result, (width, offset)
    p.click('#dcStore')
    contact = p.evaluate('DesignContacts.snapshot()')
    assert contact
    p.evaluate('closeContractDataModal()')
    # Только телефона, почты и номера с датой недостаточно для договора.
    assert not p.evaluate('designReady(designSnapshot())')
    p.evaluate('''() => {
        const sample = {cdBirthDate:'1991-01-01', cdRegAddress:'Учебный адрес',
          cdPassport:'0000 123456', cdPassportDate:'2021-01-01', cdPassportIssuer:'Учебный отдел',
          cdPassportCode:'000-001', cdPlotAddress:'Учебный участок', cdCadastral:'00:00:0000000:01'};
        for (const [id,value] of Object.entries(sample)) document.getElementById(id).value=value;
        updateContractDataStatus();
    }''')
    assert p.evaluate('getContractDataStatus().filled===12 && designReady(designSnapshot())')
    p.click('#dpSave')
    p.wait_for_selector('.design-board-card')
    assert p.locator('.design-board-card .dsk-foot button').inner_text() == 'Подписан'
    key = p.evaluate('activePresetId')
    assert p.evaluate('designRecords()[activePresetId].designStage') == 'new'
    p.click('.design-load')
    p.click('#paymentPlanBtn')
    p.click('#ppPanel .pp-addwrap button')
    assert p.evaluate('ppState[1].amounts.length') == 4
    p.click('#ppPanel [onclick^=ppReset]')
    assert not p.evaluate('designPlanBalanced()')
    p.click('#ppPanel [onclick^=ppDistribute]')
    assert p.evaluate('ppState[1].amounts') == [81250,40625,40625]
    for i, value in enumerate(['40','35']):
        part = p.locator(f'#pprow_1_{i} .pp-pct')
        part.fill(value)
        part.blur()
    assert p.evaluate('ppState[1].amounts') == [65000,56875,40625]
    p.evaluate('closePaymentPlan()')
    p.fill('#contractNumber', '12345679')
    p.evaluate('автосохранитьПресет()')
    assert p.evaluate('designRecords()[activePresetId].state.contractNumber') == '12345679'
    assert p.evaluate('!_пресеты[activePresetId] && !_очередь()[activePresetId]')
    login()
    p.evaluate('id=>loadPreset(id)', key)
    p.wait_for_selector('#dpArea')
    assert chip.inner_text() == 'Мой пресет'
    assert p.input_value('#dpSteps input[data-stage=ar]') == '18'
    assert p.evaluate('DesignContacts.snapshot()') == contact
    assert p.evaluate('designPrice()') == 162500
    assert p.evaluate('invoiceAccess() && !markAccess("contract")')
    assert p.evaluate('invoiceModel().total') == 65000
    p.click('#printPreviewWrap')
    p.wait_for_selector('#invoicePanel')
    # Размер листа должен меняться и после завершения начальной загрузки.
    p.wait_for_timeout(900)
    for width in (1440, 834, 390, 320):
        p.set_viewport_size({'width': width, 'height': 844})
        p.wait_for_function('''() => {
            const frame = document.querySelector('#contractPreviewDoc iframe');
            const paper = frame?.contentDocument.querySelector('.inv-paper');
            return paper && Math.abs(paper.getBoundingClientRect().width -
                Math.min(frame.clientWidth, 210*96/25.4)) < 2;
        }''')
    assert p.evaluate('invoiceModel().number') == '12345679-ПР/1'
    p.click('[data-payment-mode=cash]')
    p.wait_for_selector('#koNum')
    assert not p.locator('[data-marks=cash]').count()
    assert p.evaluate('previewEntity') == 'cash'
    assert p.evaluate("документыКомплекта().filter(x=>x.можно).map(x=>x.к)") == ['cash']
    assert '12345679-ПР' in p.evaluate('htmlОткрытогоДокумента()')
    assert p.evaluate('платежиОрдера()[0].amount') == 65000
    # Сверяем оба отпечатка КО-1 с первым этапом плана, включая сумму прописью.
    cash = p.frame_locator('#contractPreviewDoc iframe').locator('.ko')
    assert ''.join(cash.locator('.pko .acc td:nth-child(6)').inner_text().split()) == '65000-00'
    assert ''.join(cash.locator('.rc .rub .fv').first.inner_text().split()) == '65000'
    for side in ('.pko', '.rc'):
        assert 'Шестьдесят пять тысяч' in cash.locator(side).inner_text()
    assert p.evaluate('суммаПрописью(10**12)') == 'Один триллион'
    for width in (320, 390, 834, 1440, 390):
        p.set_viewport_size({'width': width, 'height': 844})
        p.wait_for_function('''() => {
            const frame = document.querySelector('#contractPreviewDoc iframe');
            const sheet = frame.contentDocument.querySelector('.paper');
            if (!sheet || sheet.offsetWidth !== 794) return false;
            const rect = sheet.getBoundingClientRect();
            const stub = sheet.querySelector('.ko .rc').getBoundingClientRect();
            return Math.abs(rect.width - Math.min(frame.clientWidth - 16, 794)) < 2 &&
                rect.bottom <= frame.clientHeight + 1 && stub.right <= rect.right &&
                sheet.querySelector('[data-accountant] .n').offsetHeight < 45;
        }''')
    for role in ['manager','admin','editor','specialist']:
        p.evaluate("role=>{window._sbProfile.role=role;refreshContractPreview()}", role)
        assert p.locator('[data-marks=cash] input').count() == (2 if role in ('admin','specialist') else 0)
    p.evaluate("window._sbProfile.role='manager'")
    p.fill('#koNum', '817')
    p.evaluate('closePrintPreview()')
    p.evaluate('автосохранитьПресет()')
    p.evaluate("switchTech('frame',{вЖурнал:true})")
    assert p.evaluate("currentTech==='frame' && !activePresetId")
    assert p.evaluate("DesignContacts.snapshot()") == contact
    assert not p.input_value('#contractNumber')
    check_contact_editor(p, key, contact)
    p.evaluate("switchTech('steam',{вЖурнал:true})")
    assert p.evaluate("currentTech==='steam' && !document.body.classList.contains('tech-design')")
    p.evaluate('id=>loadPreset(id)', key)
    assert p.evaluate('invoiceModel().total') == 65000
    assert p.evaluate("paymentMode()==='cash' && _ордер.номер==='817'")
    p.fill('#dpArea', '66')
    assert p.evaluate('ppState[1].amounts') == [82500, 41250, 41250]
    p.evaluate('designSyncPlan([0,50,50])')
    assert p.evaluate('invoiceModel().total') == 82500
    assert p.evaluate('_ордер.отмечены[1]') == [2]
    p.evaluate('_ордер.отмечены[1]=[1,3]')
    assert p.evaluate('платежиОрдера().map(r=>r.no)') == [3]
    p.evaluate('_ордер.отмечены[1]=[]')
    assert not p.evaluate('платежиОрдера().length')
    p.evaluate('window._sbProfile.is_active=false')
    assert not p.evaluate('invoiceAccess() || markAccess("invoice")')
    assert not errors, errors
    print('OK: Design, contact, board, payment, reload, invoice, frame, steam and access')


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv('BM_CHROMIUM', '/usr/bin/chromium'))
        run(browser.new_page(viewport={'width': 390, 'height': 844}, locale='ru-RU'))
        browser.close()
