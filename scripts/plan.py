"""Resolve a release and derive its reproducible build identity.
[INPUT] Upstream releases, tracked customization tree and published channel state.
[OUTPUT] Actions outputs and build.json. [POS] First stage of the build workflow.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path
from urllib.parse import quote

UPSTREAM = 'mmwx-group/meowC'


def command(*args):
    return subprocess.check_output(args, text=True).strip()


def api(path):
    return json.loads(command('gh', 'api', path))


def main():
    brand = json.loads(Path('config/branding.json').read_text())
    channel = os.getenv('CHANNEL') or brand['channel']
    if channel not in ('stable', 'beta'):
        raise ValueError('Invalid channel')
    ref = os.getenv('UPSTREAM_REF')
    if not ref:
        ref = next(r['tag_name'] for r in api(f'repos/{UPSTREAM}/releases?per_page=100')
                   if not r['prerelease'] and not r['draft'] and re.fullmatch(r'v?\d+\.\d+\.\d+', r['tag_name']))
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}', ref):
        raise ValueError('Expected a tag or full commit SHA')
    if not re.fullmatch('[a-fA-F0-9]{40}', ref):
        api(f'repos/{UPSTREAM}/git/ref/tags/{quote(ref)}')
    sha = api(f'repos/{UPSTREAM}/commits/{quote(ref)}')['sha']
    lock = json.loads(Path('upstream.lock').read_text())
    if ref == lock['tag'] and sha != lock['sha']:
        raise ValueError('The reviewed upstream tag moved')
    repo = os.environ['GITHUB_REPOSITORY']
    if brand['repository'] != f'https://github.com/{repo}':
        raise ValueError('Release repository and branding.repository differ')
    tree = command('git', 'ls-tree', 'HEAD', '--', '.github/workflows', 'branding', 'config', 'scripts', 'licenses', 'patches', 'upstream.lock', 'LICENSE')
    fingerprint = hashlib.sha256(f'{sha}\n{tree}\n{channel}'.encode()).hexdigest()
    releases = json.loads(command('gh', 'release', 'list', '--repo', repo, '--limit', '100', '--json', 'tagName,isDraft,isPrerelease'))
    latest = next((r for r in releases if not r['isDraft'] and r['isPrerelease'] == (channel == 'beta')), None)
    required = True
    if latest:
        previous = json.loads(command('gh', 'release', 'download', latest['tagName'], '--repo', repo, '--pattern', 'build.json', '--output', '-'))
        if previous['sha'] == sha and previous['channel'] == channel:
            if previous['fingerprint'] == fingerprint:
                required = False
            else:
                # A change limited to release detection does not affect compiled packages.
                commit = previous['recipe']
                if not re.fullmatch('[a-f0-9]{40}', commit): raise ValueError('Invalid recipe SHA in release')
                if subprocess.run(['git', 'cat-file', '-e', commit], stderr=subprocess.DEVNULL).returncode:
                    command('git', 'fetch', '--depth=1', 'origin', commit)
                result = subprocess.run(['git', 'diff', '--quiet', commit, 'HEAD', '--', '.github/workflows', 'branding', 'config', 'scripts', 'licenses', 'patches', 'upstream.lock', 'LICENSE', ':(exclude)scripts/plan.py'])
                if result.returncode not in (0, 1): raise RuntimeError('Cannot compare release recipes')
                required = result.returncode == 1
    required = required or os.getenv('FORCE') == 'true'
    n = int(os.environ['GITHUB_RUN_NUMBER'])
    version = f'1.0.{n}'
    data = dict(ref=ref, sha=sha, channel=channel, fingerprint=fingerprint, build=n, version=version,
                tag=f'v{version}' + ('-beta' if channel == 'beta' else ''), recipe=command('git','rev-parse','HEAD'),
                required=str(required).lower())
    Path('build.json').write_text(json.dumps(data, indent=2)+'\n')
    print(json.dumps(data, indent=2))
    if 'GITHUB_OUTPUT' in os.environ:
        with open(os.environ['GITHUB_OUTPUT'], 'a') as out:
            for k,v in data.items(): print(f'{k}={v}', file=out)


if __name__ == '__main__':
    main()
