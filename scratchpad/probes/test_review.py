"""Offline regression test using only a disposable repository."""
from pathlib import Path
import shutil
import subprocess
import tempfile

src = Path(__file__).resolve().parent


def test_review():
    with tempfile.TemporaryDirectory() as root:
        def run(*cmd, ok=True, stdin=None):
            p = subprocess.run(cmd, cwd=root, text=True, capture_output=True, input=stdin)
            assert (p.returncode == 0) == ok, (cmd, p.stderr)
            return p.stdout.strip() if ok else p.stderr

        def commit(path, value):
            (Path(root) / path).write_text(value)
            run('git', 'add', path)
            run('git', '-c', 'user.name=QA', '-c', 'user.email=test@example.invalid',
                'commit', '-m', value)
            return run('git', 'rev-parse', 'HEAD')

        run('git', 'init')
        base = commit('readme.md', 'base')
        tip = commit('index.html', 'new')
        checker = shutil.copy(src / 'check_review.py', root)
        refs = [base, tip]

        def check(*args, ok=True):
            return run('python3', checker, *refs, *args, ok=ok)

        def record(role, note, result='pass'):
            check('--record', 'bmsk_'+role, '--result', result, '--evidence', note)

        for name in ('pre-push-review', 'pre-push-isolation'):
            hook = shutil.copy(src / name, root)
            line = f'HEAD {tip} refs/heads/main {base}\n'
            assert 'bmsk_qa' in run('sh', hook, stdin=line, ok=False)
            run('sh', hook, stdin=line.replace('/main', '/topic'))
        record('qa', 'layout')
        assert 'bmsk_designer' in check(ok=False)
        record('designer', 'edges', 'fail')
        check(ok=False)
        record('designer', 'layout')
        check(ok=False)
        record('designer', 'edges')
        check()
        run('sh', Path(root) / 'pre-push-review', stdin=line)
        refs[1] = commit('index.html', 'updated')
        check(ok=False)
        refs = [refs[1], commit('notes.md', 'notes')]
        record('qa', 'read notes')
        check()
        refs = ['--file', 'index.html']
        check(ok=False)
        record('qa', 'position')
        record('designer', 'color')
        check()
        (Path(root) / 'index.html').write_text('changed')
        check(ok=False)


if __name__ == '__main__':
    test_review()
    print('OK')
