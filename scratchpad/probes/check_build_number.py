"""Check both visible test build numbers before a Pages deployment."""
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
    expected = last + 1 if previous == version else 1
    if current != expected:
        raise SystemExit(f'Expected {version} ({expected}), found ({current})')
    print(f'OK {version} ({current})')
