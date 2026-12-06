#!/usr/bin/env python3
"""[INPUT] Repository configuration and scripts.
[OUTPUT] Static validation report.
[POS] Local preflight before GitHub Actions.
[PROTOCOL] Update this header on change, then check AGENTS.md
"""
from __future__ import annotations
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def main() -> int:
    config = json.loads((ROOT / 'config' / 'branding.json').read_text())
    required = ('sourceVersion','displayName','internalName','brandName','packageName','logo','repository','channel','updateUrl','colors','links','panel','features','android','windows','linux')
    missing = [key for key in required if key not in config]
    if missing: raise SystemExit('missing branding keys: ' + ', '.join(missing))
    windows = config['windows']
    windows_required = (
        'legacyInstallerAppId',
        'legacyInstallerAppIds',
        'legacyInternalNames',
        'legacyTaskNames',
        'legacyUserDataPaths',
        'legacyLocalDataPaths',
        'legacyRegistryKeys',
        'currentUserDataPaths',
        'currentLocalDataPaths',
        'currentRegistryKeys',
    )
    missing_windows = [key for key in windows_required if key not in windows]
    if missing_windows: raise SystemExit('missing Windows migration keys: ' + ', '.join(missing_windows))
    for key in windows_required[2:]:
        values = windows[key]
        if not isinstance(values, list) or not values or any(not isinstance(value, str) or not value for value in values):
            raise SystemExit(f'Windows migration key must be a non-empty string array: {key}')
    if windows['legacyInstallerAppId'].upper() not in {value.upper() for value in windows['legacyInstallerAppIds']}:
        raise SystemExit('legacyInstallerAppId must be included in legacyInstallerAppIds')
    logo = (ROOT / config['logo']).resolve()
    if not logo.is_file() or not logo.is_relative_to(ROOT): raise SystemExit('logo must be a repository file')
    subprocess.run([sys.executable, '-m', 'py_compile', *map(str, (ROOT / 'scripts').glob('*.py'))], check=True)
    lock = json.loads((ROOT / 'upstream.lock').read_text())
    tag = lock.get('tag')
    if (not isinstance(tag, str) or re.fullmatch(r'v\d+\.\d+\.\d+', tag) is None
            or not isinstance(lock.get('sha'), str) or len(lock['sha']) != 40
            or not isinstance(lock.get('core'), str) or len(lock['core']) != 40):
        raise SystemExit('invalid upstream lock')
    if config['sourceVersion'] != tag.removeprefix('v'): raise SystemExit('sourceVersion does not match upstream lock')
    print('configuration, logo, Python syntax and upstream lock passed')

if __name__ == '__main__': main()
