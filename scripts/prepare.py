"""Prepare the source shared by the compiler and the release archive.
[INPUT] Resolved build.json, pinned upstream Git checkout and branding recipe.
[OUTPUT] An auditable source tree. [POS] Runs before any compiler or signing step.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path


def run(*args):
    subprocess.run(args, check=True)


def main():
    src = Path(sys.argv[1]).resolve()
    build = json.loads(Path('build.json').read_text())
    lock = json.loads(Path('upstream.lock').read_text())
    sha = subprocess.check_output(['git','-C',src,'rev-parse','HEAD'],text=True).strip()
    if sha != build['sha']:
        raise ValueError('Unexpected upstream checkout')
    for name, expected in lock['contracts'].items():
        if hashlib.sha256((src/name).read_bytes()).hexdigest() != expected:
            raise ValueError(f'Review changed upstream contract: {name}')
    run('git','-C',src,'submodule','update','--init','--recursive','--depth=1')
    core = src/'core/Clash.Meta'
    build['core'] = subprocess.check_output(['git','-C',core,'rev-parse','HEAD'],text=True).strip()
    for arch, expected in lock['wintun'].items():
        dll = core/f'third_party/sing-tun/internal/wintun/{arch}/wintun.dll'
        if hashlib.sha256(dll.read_bytes()).hexdigest() != expected:
            raise ValueError('Review Wintun binary and distribution terms')
    pubspec = src/'pubspec.yaml'
    text = pubspec.read_text()
    pattern = r'(?m)^version: (\d+\.\d+\.\d+)\+(\d+)$'
    match = re.search(pattern,text)
    if not match:
        raise ValueError('Unknown upstream version format')
    build['upstreamVersion'] = match[1]
    for patch in sorted(Path('patches').glob('*.patch')):
        run('git','-C',src,'apply','--check',patch.resolve())
        run('git','-C',src,'apply',patch.resolve())
    run(sys.executable,'scripts/identity.py',src)
    run(sys.executable,'scripts/assets.py',src)
    run(sys.executable,'scripts/updates.py',src,build['channel'])
    pubspec.write_text(re.sub(pattern,f"version: {build['version']}+{build['build']}",pubspec.read_text(),count=1))
    run('git','-C',core,'diff','--exit-code','HEAD')
    recipe = src/'customization'
    recipe.mkdir()
    for n in ['.github','branding','config','licenses','scripts','patches','LICENSE','upstream.lock','README.md','AGENTS.md']:
        p=Path(n)
        if p.is_dir(): shutil.copytree(p,recipe/n,ignore=shutil.ignore_patterns('__pycache__'))
        elif p.is_file(): shutil.copyfile(p,recipe/n)
    (recipe/'build.json').write_text(json.dumps(build,indent=2)+'\n')
    shutil.copyfile('licenses/Wintun.txt',src/'windows/packaging/exe/Wintun-LICENSE.txt')


if __name__ == '__main__':
    main()
