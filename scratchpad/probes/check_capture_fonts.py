"""Verify real Cyrillic glyphs in screenshots before making release notes or PDFs."""
from pathlib import Path
def load_fonts(page):
    css=Path(__file__).with_name('шрифты_google.css').read_text()
    page.route('**/fonts.googleapis.com/**',lambda route:route.fulfill(content_type='text/css',body=css))
def verify_fonts(page,root):
    page.evaluate('document.fonts.ready')
    nodes=root.evaluate("""root=>[root,...root.querySelectorAll('*')].filter(el=>el.getClientRects().length && getComputedStyle(el).visibility==='visible' && [...el.childNodes].some(n=>n.nodeType===3 && /[а-яё]/i.test(n.textContent))).map((el,i)=>{el.dataset.fontProbe=i;return getComputedStyle(el).fontFamily.split(',')[0].replace(/['"]/g,'')})""")
    c=page.context.new_cdp_session(page)
    try:
        c.send('DOM.enable')
        c.send('CSS.enable')
        doc=c.send('DOM.getDocument')['root']['nodeId']
        assert nodes, 'No Cyrillic text in screenshot'
        used=set()
        for i,expected in enumerate(nodes):
            node=c.send('DOM.querySelector',{'nodeId':doc,'selector':f'[data-font-probe="{i}"]'})['nodeId']
            fonts=c.send('CSS.getPlatformFontsForNode',{'nodeId':node})['fonts']
            actual={x['familyName'] for x in fonts if x['glyphCount']}
            assert any(x['isCustomFont'] and x['familyName'].startswith(expected) for x in fonts), (i,expected,actual)
            used.update(actual)
        return sorted(used)
    finally:
        c.detach()
        page.evaluate("""document.querySelectorAll('[data-font-probe]').forEach(el=>delete el.dataset.fontProbe)""")
