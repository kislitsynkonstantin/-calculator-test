"""Produce a disposable calculator for offline checks. No live credentials or cloud sessions."""
from pathlib import Path
import base64, json, re, sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def render():
    html = (ROOT / 'index.html').read_text()
    stub = (HERE / 'stub_sb.js').read_text()
    data = json.loads((HERE / 'kit_fixture.json').read_text())
    data['profiles'] = [dict(id='u-проба', role='admin', first_name='Проба', app_settings={})]
    data['pricing_sections'].append(dict(product='frame',section_key='steam_over',pct=0,fixed=120000))
    setup = 'window.__ТАБЛИЦЫ=Object.assign(window.__ТАБЛИЦЫ||{},' + json.dumps(data) + ');'
    script = (stub + '\n' + setup).replace('</script', '<\\/script')
    marker = '<script src="https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2"></script>'
    assert html.count(marker) == 1
    html = html.replace(marker, '<script>' + script + '</script>')
    for key, dummy in [('_SB_URL','https://offline.invalid'),('_SB_KEY','fixture')]:
        html, count = re.subn(r"const " + key + r" = '[^']+';", f"const {key} = '{dummy}';", html)
        assert count == 1
    if '.supabase.co' in html or 'eyJhbGciOi' in html:
        raise ValueError('Cloud configuration found')
    policy = """<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; font-src data:; connect-src 'none'; base-uri 'none'; form-action 'none'; frame-src 'none'">"""
    head, body = html.split('</head>', 1)
    html = re.sub(r'<link [^>]+>', '', head) + '</head>' + body
    fonts = ''
    for family in ['Geologica','Unbounded']:
        raw = (ROOT / 'assets/fonts' / (family.lower()+'.woff2')).read_bytes()
        fonts += '@font-face{font-family:'+family+';src:url(data:font/woff2;base64,'+base64.b64encode(raw).decode()+')}'
    html = html.replace('<head>', '<head>'+policy+'<meta charset="utf-8"><style>'+fonts+'</style>',1)
    return html.replace('<body class="ui-blank">', '''<body class="ui-blank"><aside style="position:fixed;top:0;left:0;background:#ffda78;color:#211b0a;font:600 12px sans-serif;z-index:2147483647;pointer-events:none;padding:4px 8px">Учебный расчёт · без облака · не вводи данные клиентов</aside>''',1)


if __name__ == '__main__':
    dest = Path(sys.argv[1]).resolve()
    if dest.is_relative_to(ROOT) or dest.suffix != '.html':
        raise ValueError('Choose a separate HTML file outside the repository')
    dest.write_text(render())
