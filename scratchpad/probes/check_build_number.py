"""Check both visible test build numbers before a Pages deployment."""
import os
from pathlib import Path
import re
import subprocess
import sys


def badges(ref):
    html = subprocess.check_output(['git', 'show', ref + ':index.html']).decode()
    result = []
    for name in ('loginVersionBadge', 'versionBadge'):
        labels = re.findall(r'id="' + name + r'"[^>]*>\s*(v\d+\.\d+\.\d+) \((\d+)\)\s*<', html)
        if len(labels) != 1:
            raise SystemExit('Missing or ambiguous test build in ' + name)
        result.append(labels[0])
    if result[0] != result[1]:
        raise SystemExit('Test build numbers differ')
    version, number = result[0]
    return version, int(number)


if __name__ == '__main__':
    old, new = sys.argv[1:]
    previous, last = badges(old)
    version, current = badges(new)
    # The hook already uses this checkout as its production reference.
    prod = Path(os.environ.get('BMSK_PROD_ROOT', '/workspace/calculator')) / 'index.html'
    if prod.is_file():
        source = prod.read_text(encoding='utf-8')
        released = re.findall(r'id="(?:loginVersionBadge|versionBadge)"[^>]*>\s*v(\d+\.\d+\.\d+)\s*<', source)
        if len(released) != 2 or released[0] != released[1]:
            raise SystemExit('Check production version badges in ' + str(prod))
        if tuple(map(int, version[1:].split('.'))) <= tuple(map(int, released[0].split('.'))):
            raise SystemExit(f'Production already released v{released[0]}. Start the next version at (1).')
    # Renumber only the December test series. Stone starts its own series later.
    renamed = (previous, last, version) == ('v2.6.1', 5, 'v2.5.24') and (
        subprocess.check_output(['git','rev-parse',old]).decode().strip()
        == '1f49223610fb38bfdaa14d7b1609b47d6eccbb14')
    expected = last + 1 if previous == version or renamed else 1
    if current != expected:
        raise SystemExit(f'Expected {version} ({expected}), found ({current})')
    print(f'OK {version} ({current})')
