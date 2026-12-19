"""Проверка значка на странице калькулятора без внешних запросов."""
from playwright.sync_api import sync_playwright
import check_preset_chip as м

server, port = м.сервер()
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=м.хром())
        t = b.new_page()
        t.route('**/*', lambda r: r.continue_() if r.request.url.startswith(f'http://127.0.0.1:{port}/') else r.abort())
        t.add_init_script(м.ЗАГЛУШКА)
        t.add_init_script(м.ТАБЛИЦЫ_JS)
        t.goto(f'http://127.0.0.1:{port}/')
        for w in (390,768,1440):
            t.set_viewport_size(dict(width=w,height=844))
            t.evaluate('toggleDarkMode()')
            t.wait_for_timeout(400)
            t.screenshot(path=f'/tmp/icon-{w}.png')
            assert t.evaluate("""async () => {
              const link = document.querySelector('link[rel=apple-touch-icon]');
              if(link.getAttribute('href')!=='bmsk-touch-v2.png' || document.querySelector('link[rel=icon]').href!==link.href) return false;
              if(!link.href.startsWith(location.origin+'/') || link.sizes.value!=='180x180') return false;
              for(const l of document.querySelectorAll('link[rel=icon],link[rel=apple-touch-icon]')){
                const img=new Image();img.src=l.href;await img.decode();
                if(img.naturalWidth!==180||img.naturalHeight!==180)return false;
              }
              return true;
            }""")
finally:
    server.shutdown()
