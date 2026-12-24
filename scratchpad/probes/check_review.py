"""Require independent review of the current diff or delivered file."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile


def git(*args):
    return subprocess.check_output(['git', *args]).decode().strip()


def target(args):
    if args.file and not args.refs:
        path = Path(args.file).resolve(strict=True)
        return 'file-' + git('hash-object', '--no-filters', '--', str(path)), True
    if args.file or len(args.refs) != 2:
        raise SystemExit('Expected BASE CANDIDATE or --file PATH')
    base, tip = [git('rev-parse', '--verify', '--end-of-options', r+'^{commit}') for r in args.refs]
    paths = git('diff','--no-renames','--name-only','-z',base,tip).split('\0')
    visual = any(p.lower().endswith(('.html','.htm','.css','.scss','.js','.mjs','.ts',
                    '.tsx','.jsx','.svg','.png','.jpg','.jpeg','.webp','.pdf','.woff','.woff2','.ttf'))
                 or p.startswith(('mockups/', 'assets/')) for p in paths if p)
    return base + '-' + tip, visual


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('refs', nargs='*')
    parser.add_argument('--file')
    parser.add_argument('--record', choices=['bmsk_designer','bmsk_qa'])
    parser.add_argument('--result', choices=['pass','fail'])
    parser.add_argument('--evidence')
    args = parser.parse_args()
    key, visual = target(args)
    folder = Path(git('rev-parse','--git-common-dir')) / 'bmsk-reviews' / key
    roles = ['bmsk_qa'] + (['bmsk_designer'] if visual else [])
    if args.record:
        if not args.result or not (args.evidence or '').strip():
            parser.error('Provide --result and --evidence with checks and observations')
        folder.mkdir(parents=True, exist_ok=True)
        record = dict(target=key, role=args.record, result=args.result, evidence=args.evidence.strip())
        with tempfile.NamedTemporaryFile('w', dir=folder, delete=False, encoding='utf-8') as tmp:
            json.dump(record, tmp, ensure_ascii=False)
        Path(tmp.name).replace(folder / (args.record+'.json'))
        print('Recorded', args.record, args.result, key)
        return
    missing = []
    evidence = set()
    for role in roles:
        try:
            row = json.loads((folder / (role+'.json')).read_text(encoding='utf-8'))
            note = row['evidence'].strip()
            if (row['target'] != key or row['role'] != role or row['result'] != 'pass'
                    or not note or note in evidence):
                missing.append(role)
            evidence.add(note)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            missing.append(role)
    if missing:
        raise SystemExit('СТОП. Нет положительного заключения для этой версии: '+', '.join(missing))
    print('OK', ', '.join(roles), key)


if __name__ == '__main__':
    main()
