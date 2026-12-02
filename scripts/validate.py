#!/usr/bin/env python3
"""[INPUT] Repository configuration and scripts. [OUTPUT] Static validation report.
[POS] Local preflight before GitHub Actions. [PROTOCOL]: Update this header on change, then check AGENTS.md
"""
from __future__ import annotations
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def main() -> int:
    config = json.loads((ROOT / 'config' / 'branding.json').read_text())
    required = ('sourceVersion','displayName','internalName','brandName','packageName','logo','repository','channel','updateUrl','colors','links','panel','features','android','windows','linux')
    missing = [key for key in required if key not in config]
    if missing: raise SystemExit('missing branding keys: ' + ', '.join(missing))
    logo = (ROOT / config['logo']).resolve()
    if not logo.is_file() or not logo.is_relative_to(ROOT): raise SystemExit('logo must be a repository file')
    subprocess.run([sys.executable, '-m', 'py_compile', *map(str, (ROOT / 'scripts').glob('*.py'))], check=True)
    lock = json.loads((ROOT / 'upstream.lock').read_text())
    if lock['tag'] != 'v0.6.4' or len(lock['sha']) != 40 or len(lock['core']) != 40: raise SystemExit('invalid upstream lock')
    print('configuration, logo, Python syntax and upstream lock passed')

if __name__ == '__main__': main()
