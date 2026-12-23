"""Compare a private Storage export to storage_inventory.sql; print no filenames.

For single-part uploads whose ETag equals the MD5 of the bytes. A mismatch
requires investigation, including provider ETag semantics and snapshot times.
"""
import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

BUCKETS = ['avatars', 'preset-chat', 'preset-photos']


def inventory(root):
    rows = []
    for bucket in BUCKETS:
        base = root / bucket
        if base.is_symlink() or not base.is_dir():
            raise ValueError('Missing or linked bucket: ' + bucket)
        lines, size = [], 0
        for path in base.rglob('*'):
            if path.is_symlink():
                raise ValueError('Unexpected symbolic link')
            if path.is_dir():
                continue
            if not path.is_file():
                raise ValueError('Unexpected file type')
            object_id = hashlib.sha256(path.relative_to(base).as_posix().encode()).hexdigest()
            tag = hashlib.md5(usedforsecurity=False)  # Storage ETag compatibility only
            length = 0
            with path.open('rb') as file:
                while chunk := file.read(1024 * 1024):
                    tag.update(chunk)
                    length += len(chunk)
            size += length
            lines.append(f'{object_id}:{length}:{tag.hexdigest()}')
        digest = hashlib.sha256('\n'.join(sorted(lines)).encode()).hexdigest()
        rows.append(dict(bucket_id=bucket, files=len(lines), bytes=size, unsupported=0, digest=digest))
    return rows


def verify(root, expected):
    if len(expected) != 3 or any(row['unsupported'] or not row['files'] for row in expected):
        raise ValueError('Incomplete snapshot or unsupported ETags')
    if inventory(root) != sorted(expected, key=lambda row: row['bucket_id']):
        raise ValueError('Storage snapshot mismatch')


def self_test():
    with TemporaryDirectory() as name:
        root = Path(name)
        for bucket in BUCKETS:
            (root / bucket).mkdir()
            (root / bucket / 'пример').write_bytes(b'abc')
        expected = inventory(root)
        verify(root, expected)
        for content in (b'abd', None):
            path = root / 'avatars' / 'пример'
            if content is None:
                path.unlink()
            else:
                path.write_bytes(content)
            try:
                verify(root, expected)
            except ValueError:
                continue
            raise AssertionError('Bad copy passed')
    print('PASS: complete, damaged and missing Storage objects')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-test', action='store_true')
    parser.add_argument('--root', type=Path)
    parser.add_argument('--manifest', type=Path)
    args = parser.parse_args()
    if args.self_test:
        self_test()
    elif args.root and args.manifest:
        try:
            verify(args.root, json.loads(args.manifest.read_text()))
        except (OSError, ValueError, KeyError, TypeError):
            raise SystemExit('STOP: unreadable or mismatched snapshot')
        print('PASS: Storage inventory matches')
    else:
        parser.error('provide --root and --manifest, or --self-test')
