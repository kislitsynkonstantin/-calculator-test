"""Читает фрагменты текущего калькулятора и утверждённых макетов без сети."""
import argparse
from functools import lru_cache
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
APP = "index.html"
MOCK = "mockups/preset-interface/"
# Уникальное начало и ближайшая правая граница (не входит в результат).
ROW = ('<div class="al-frow" id="alTypesRow">', '\n    </div>')
PARTS = {
    "actions": {
        APP: [
            (':root[data-tone="bmsk"] body.ui-blank { --preset-action:', '</style>'),
            ('const значкиДействий =', 'function makeCardPreset('),
            ('\n    <div class="pcard-actions" onclick=', '${shortCode ?'),
            ('\n    <div class="shared-pcard-actions">', '${sp.short_code ?'),
        ],
        MOCK + 'open-outline.html': [('\n.bar{padding:9px', 'footer{min-height')],
    },
    "rename": {
        APP: [
            ('.rename-title {', '.pcard-code-row:has'),
            ('function начатьПравкуИмени(', 'function обновитьСвоёИмя('),
            ('let первоеКасание=', 'function заполнитьКарточкуЗначка('),
            ('+ (можноМенятьЗаголовок(о) ?', '\n'),
        ],
        MOCK + 'rename-inline.html': [('<form id="inline-rename"', '<div class="tabs">')],
    },
    "approval": {
        APP: [
            ('.pcard-code-row:has(.pcard-approved)', 'body.dark .pcard-code-row'),
            ('function отметкаСогласования(', 'function карточкаОбщего('),
            ("${поКоду ? '' : отметкаСогласования(sc)}", '\n'),
        ],
        MOCK + 'preset-approval.html': [('<span>01</span> Статус строкой', '</section>')],
    },
    "filter": {
        APP: [ROW, ('const AL_ГРУППЫ =', 'function alРисовать('),
              ('#alTypesMenu{width:min(', '.al-sel-menu{position:absolute;')],
        MOCK + 'log-events.html': [ROW],
    },
    "viewer": {
        APP: [
            ('const ЗНАЧОК_ПОДЕЛИТЬСЯ =', 'const ЗНАЧОК_НАЗАД ='),
            ('эл.innerHTML = \'<div class="ch-view-bar">', '\n  //'),
            ('.ch-view-bar{', '.ch-view-body{'),
        ],
    },
    "code": {
        APP: [
            ('.pcode-drop { position:', '\n/*'),
            ('function кнопкаУбратьНайденный(', '\n//'),
            ('body.ui-blank #presetPanel .shared-pcard-actions button.btn-shared-use:only-child', '\n'),
        ],
    },
}


@lru_cache(maxsize=None)
def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def extract(path, start, end):
    source = read(path)
    if source.count(start) != 1:
        raise ValueError(f"{path}: начало {start!r} найдено {source.count(start)} раз, требуется одно")
    i = source.index(start)
    j = source.find(end, i + len(start))
    if j == -1:
        raise ValueError(f"{path}: после {start!r} нет границы {end!r}")
    code = source[i:j].strip()
    if len(code) > 9500 or re.search(r"base64|[A-Za-z0-9+/]{150}", code, re.I):
        raise ValueError(f"{path}: проверь границы {start!r} и {end!r}, вывод заблокирован")
    return code


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("component", nargs="?", choices=PARTS)
    parser.add_argument("--check", action="store_true", help="проверить границы без вывода кода")
    args = parser.parse_args()
    if not (args.check or args.component):
        parser.print_help()
        return 0
    failed = False
    for name, sources in PARTS.items():
        if args.component and name != args.component:
            continue
        try:
            chunks = [f"--- {path} ---\n{extract(path, *pair)}"
                      for path, pairs in sources.items() for pair in pairs]
        except (ValueError, OSError) as err:
            print(f"{name}: {err}", file=sys.stderr)
            failed = True
            continue
        print(f"{name}: OK" if args.check else "\n\n".join(chunks))
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
