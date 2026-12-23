import os
from playwright.sync_api import sync_playwright
from build_training import render

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path=os.environ['BM_CHROMIUM'])
    page = b.new_page(service_workers='block')
    requests, errors = [], []
    page.on('pageerror', lambda e: errors.append(str(e)))
    def route(r):
        if r.request.url == 'http://127.0.0.1:9811/':
            return r.fulfill(content_type='text/html; charset=utf-8',body=render())
        requests.append(r.request.url.split('/')[2])
        r.abort()
    page.route('**/*',route)
    page.goto('http://127.0.0.1:9811/')
    page.wait_for_timeout(2000)
    print('Errors',errors[:3], 'External',requests[:3])
    assert page.get_by_text('Учебный расчёт · без облака',exact=False).is_visible()
    page.wait_for_function('window._pricingLoaded && window._sbProfile?.role === "admin"',timeout=20000)
    page.evaluate('''() => {selectProjectOption(PROJECTS.findIndex(p=>p[0]==='Проба дом 8×8')); calc()}''')
    page.wait_for_timeout(1500)
    total=page.evaluate('al2ИтогДо()')
    print('Offline total',total)
    assert total==3320000 and not errors and not requests, (errors,requests)
    b.close()
