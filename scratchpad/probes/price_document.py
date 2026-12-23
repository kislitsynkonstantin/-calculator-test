"""Verify the actual print preview against a fixed whole-ruble example."""
def check_print(page, product, expected):
    state = page.evaluate('''() => {
      const old = снятьСкидку();
      положитьСкидку({режим:'процент', процент:'2.7', сумма:0, наличные:true});
      calc();
      document.getElementById('printDoc').replaceChildren();
      openPrintPreview();
      return old;
    }''')
    try:
        page.wait_for_selector('#printDoc .bl-disc-v', state='attached', timeout=8000)
        values = page.evaluate(r'''() => ['.bl-total-v','.bl-disc-v'].map(s =>
          Number(document.querySelector('#printDoc '+s).textContent.replace(/[^0-9]/g,'')))''')
        control = [expected, (expected * 973 + 500) // 1000]
        print(product, '· печать, до и после скидки 2,7%', values)
        if values != control:
            raise AssertionError(f'{product} · печать {values}, контроль {control}')
    finally:
        page.evaluate('old => {closePrintPreview(); положитьСкидку(old); calc()}', state)
