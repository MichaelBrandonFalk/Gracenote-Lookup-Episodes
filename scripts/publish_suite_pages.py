#!/usr/bin/env python3
"""Request and await the verified Pages workflow on its permitted main branch."""
import argparse
from datetime import datetime, timezone
import json
import re
import subprocess
import time

REPO = 'MichaelBrandonFalk/Gracenote-Lookup-Episodes'


def gh(*args):
    return subprocess.check_output(['gh', *args, '--repo', REPO], text=True)


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--release', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'v(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)', args.release):
        raise ValueError('Choose an existing numeric vMAJOR.MINOR.PATCH release')
    release = json.loads(gh('release', 'view', args.release, '--json', 'tagName,isDraft,isPrerelease'))
    if release['tagName'] != args.release or release['isDraft'] or release['isPrerelease']:
        raise ValueError('Manifest publication requires a public stable release')
    started = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    gh('workflow', 'run', 'pages.yml', '--ref', 'main', '--field', 'release_tag=' + args.release)
    title = 'Download page · ' + args.release
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        runs = json.loads(gh('run', 'list', '--workflow', 'pages.yml', '--event', 'workflow_dispatch',
                             '--limit', '30', '--json', 'databaseId,displayTitle,createdAt,headBranch'))
        matching = [r for r in runs if r['displayTitle'] == title and r['headBranch'] == 'main'
                    and r['createdAt'] >= started]
        if matching:
            run_id = str(max(matching, key=lambda r: r['databaseId'])['databaseId'])
            print(f'Waiting for verified Pages deployment: https://github.com/{REPO}/actions/runs/{run_id}', flush=True)
            subprocess.run(['gh', 'run', 'watch', run_id, '--repo', REPO, '--exit-status', '--interval', '10'],
                           check=True, timeout=25 * 60)
            print('Verified Sweet Suite manifest deployed successfully.')
            return
        time.sleep(3)
    raise TimeoutError('The requested Pages workflow run did not appear; check Actions before retrying.')


if __name__ == '__main__':
    main()
