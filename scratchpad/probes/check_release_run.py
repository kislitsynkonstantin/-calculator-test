"""Require successful offline and price jobs for the exact release candidate."""
import json
import re
import subprocess
import sys

REPO = 'kislitsynkonstantin/-calculator-test'


def api(path):
    return json.loads(subprocess.check_output(['gh','api',f'repos/{REPO}/actions/{path}']))


def passed(jobs):
    results = {row['name']: row['conclusion'] for row in jobs}
    return all(results.get(job) == 'success' for job in ('offline','prices'))


def check(sha):
    if not re.fullmatch('[a-f0-9]{40}', sha):
        raise SystemExit('Expected full commit SHA')
    runs = api('workflows/database.yml/runs?head_sha=' + sha)['workflow_runs']
    eligible = [r for r in runs if r['head_sha'] == sha and r['head_repository']
                and r['head_repository']['full_name'] == REPO and r['event'] in ('push','workflow_dispatch')]
    if eligible and eligible[0]['conclusion'] == 'success':
        run = eligible[0]
        if passed(api(f"runs/{run['id']}/jobs")['jobs']):
            print('OK:',run['html_url'])
            return
    raise SystemExit('STOP: run database.yml in a test branch for this commit before publishing')


if __name__ == '__main__':
    check(sys.argv[1])
