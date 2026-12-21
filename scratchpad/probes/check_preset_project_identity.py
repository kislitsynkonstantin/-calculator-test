"""Одноимённые ручные проекты в старом и новом снимке. Только локальные данные."""
from playwright.sync_api import sync_playwright
import check_preset_chip as fixture


def check(browser, port):
    page = browser.new_page()
    origin = f'http://127.0.0.1:{port}/'
    page.route('**/*', lambda r: r.continue_() if r.request.url.startswith(origin) else r.abort())
    page.add_init_script(fixture.ЗАГЛУШКА)
    page.add_init_script(fixture.ТАБЛИЦЫ_JS)
    page.goto(origin)
    page.wait_for_function('typeof PROJECTS !== "undefined" && PROJECTS.length > 0')
    page.evaluate("""() => {
      const old = ['Одинаковое имя', 1e6, 2e6, 3e6, 1, 'двускатная', 45, 0, 0, null, null, null];
      const chosen = [...old];
      chosen[2] += 50000;
      chosen[9] = 88;
      const first = {data:old, matrixOv:{w8:123}};
      const second = {data:chosen, matrixOv:{w8:456}, params:{source:'calc'}};
      const state = {...collectState(), thickness:1, project:{name:chosen[0], isCustom:true, data:chosen},
                     matrixOverrides:second.matrixOv, customProjects:[first,second]};
      for (const cloud of [false,true]) {
        for (const reverse of [false,true]) {
          customProjects.length = 0;
          state.customProjects = reverse ? [second,first] : [first,second];
          if (cloud) {
            for (const cp of state.customProjects) {
              const row = [...cp.data];
              row[4] = '1';
              row._cloudId = 'fixture-' + row[2];
              customProjects.push(row);
              matrixOverrides.set(row, {...cp.matrixOv});
            }
          }
          restoreState(state);
          if (selectedProject[2] !== chosen[2] || selectedProject[9] !== 88)
            throw Error('Выбран одноимённый проект');
          if (cloud && matrixOverrides.get(customProjects.find(x=>x[2]===old[2])).w8 !== 123)
            throw Error('Изменились цены другого проекта');
          const saved = JSON.parse(JSON.stringify(collectState()));
          if (cloud && saved.project.cloudId !== 'fixture-2050000') throw Error('Потерян ID');
          if (saved.project.params.source !== 'calc') throw Error('Потеряны параметры');
          customProjects.length = 0;
          restoreState(saved);
          restoreState(saved);
          if (customProjects.length !== 1 || selectedProject._cloudId || matrixOverrides.get(selectedProject).w8 !== 456)
            throw Error('Повторное открытие изменило проект');
        }
      }

      const catalog = PROJECTS[0];
      const duplicate = [...chosen];
      duplicate[0] = catalog[0];
      duplicate._cloudId = 'other';
      customProjects.length = 0;
      customProjects.push(duplicate);
      matrixOverrides.set(duplicate,{w8:111});
      const base = {...state, project:{name:catalog[0],isCustom:false,data:[...catalog]},
                    customProjects:[{data:[...duplicate],matrixOv:{w8:777}}],matrixOverrides:{}};
      restoreState(base);
      if (selectedProject !== catalog) throw Error('Проект каталога подменён ручным');

      const manual = {...base, project:{name:catalog[0],isCustom:true,data:[...duplicate],cloudId:'original'}};
      restoreState(manual);
      if (selectedProject === catalog || selectedProject === duplicate || selectedProject._cloudId ||
          collectState().project.cloudId !== 'original' || matrixOverrides.has(selectedProject))
        throw Error('Взяты чужие цены или потеряна ссылка на исходный проект');
      restoreState({...manual,matrixOverrides:{w8:456}});
      if (matrixOverrides.get(selectedProject).w8 !== 456) throw Error('Цена не восстановилась');
      restoreState(manual);
      if (matrixOverrides.has(selectedProject) || matrixOverrides.get(duplicate).w8 !== 111)
        throw Error('Цена осталась от другого пресета');

      const legacy = {...state, project:{name:chosen[0],data:chosen},
        customProjects:[first,second,{data:duplicate,matrixOv:{w8:777}}]};
      restoreState(legacy);
      if (selectedProject[9] !== 88) throw Error('Старый пресет без isCustom');
      const protectedRow = selectedProject;
      restoreState({...base,customProjects:[first, {...second,matrixOv:{w8:999}}]});
      if (matrixOverrides.get(protectedRow).w8 !== 456) throw Error('Изменён соседний проект');
    }""")


if __name__ == '__main__':
    server, port = fixture.сервер()
    try:
        with sync_playwright() as pw:
            check(pw.chromium.launch(executable_path=fixture.хром()), port)
    finally:
        server.shutdown()
