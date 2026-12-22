import check_chat_mentions as m
from playwright.sync_api import sync_playwright
s,port=m.м.сервер()
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=m.м.хром(),args=['--no-sandbox'])
 old=b.new_page
 def offline(**kw):
  p=old(has_touch=kw['viewport']['width']<800,**kw)
  p.route("**/*",lambda r:r.continue_() if r.request.url.startswith("http://127.0.0.1") else r.abort())
  p.set_default_timeout(45000)
  return p
 b.new_page=offline
 for w,h in [(390,844),(1440,900),(320,700)]:
  p,errors=m.ч.начать(b,port,w,h,w>500)
  p.set_default_timeout(12000)
  code=p.evaluate("пресетКарточки().код")
  p.evaluate(m.ДАННЫЕ,code)
  m.ч.открыть(p);m.ч.вкладка(p,'m');p.wait_for_timeout(550)
  field=p.locator('#pcChatText')
  slash=p.locator('[data-act="ch-commands"]')
  assert slash.count()==0
  assert field.get_attribute('placeholder')=='Сообщение или /'
  p.locator('.pc-chin').screenshot(path=f'{m.СНИМКИ}/chat-input-{w}.png')
  click=lambda l:l.tap() if w<800 else l.click()
  field.press('/')
  assert p.locator('#pcCommands [data-cmd]').count()==21
  assert p.locator('.cmd-group').count()==4
  click(p.locator('[data-cmd-close]'))
  assert field.input_value()==''
  field.fill('Черновик')
  assert not p.locator('#pcCommands').is_visible()
  field.fill('/')
  field.press('ArrowDown')
  field.press('Enter')
  assert field.input_value()=='/комплект'
  assert p.locator('[data-cmd="комплект без тз"]').is_visible()
  field.press('Escape')
  assert not p.locator('#pcCommands').is_visible()
  field.fill('')
  field.press('/')
  assert p.evaluate("document.getElementById('pcCommands').scrollWidth<=document.getElementById('pcCommands').clientWidth")
  p.wait_for_timeout(180)
  p.locator('#presetChipCard').screenshot(path=str(m.СНИМКИ)+'/chat-command-'+str(w)+'.png')
  print(w,errors,p.evaluate('[администраторЛи(),документыКомплекта().map(d=>d.к),!!чатТекущий(),_sbProfile.role]'))
  click(p.locator('[data-cmd="изменения"]'))
  p.wait_for_timeout(350)
  p.locator('[data-cmd="изменения 7 дней"]').click()
  print(field.input_value())
  assert field.input_value()=='/изменения 7 дней'
  p.evaluate("""()=>{событияПресетаБазыЗапрос=async()=>[{event_type:'option_price_changed',total_price:2000,created_at:new Date().toISOString()}]}""")
  for cmd in ['изменения 7 дней','изменения сегодня','сводка','проверка','статистика','платежи','обычное сообщение','//текст']:
   field.fill(cmd if cmd.startswith(('обычное','//')) else '/'+cmd)
   before=p.evaluate("window.__ТАБЛИЦЫ.preset_messages.length")
   p.locator('[data-act="ch-send"]').click()
   p.wait_for_timeout(150)
   p.wait_for_function("n=>window.__ТАБЛИЦЫ.preset_messages.length===n+1",arg=before)
   result=p.evaluate('window.__ТАБЛИЦЫ.preset_messages.at(-1).body')
   print(cmd,result[:60])
   if cmd.startswith('изменения'):assert 'Изменений · 1' in result
   if cmd.startswith('//'):assert result=='/текст'
   if cmd.startswith('обычное'):assert result==cmd
  for cmd in ['/сравнить 1','/тз word','/изменения после согласования']:
   field.fill(cmd)
   p.evaluate('отправитьВЧат()')
   assert field.input_value()==cmd
  field.fill('/изменения')
  p.locator('#presetChipCard').screenshot(path=f'{m.СНИМКИ}/chat-period-{w}.png')
  assert not errors,errors
  p.close()
s.shutdown()
