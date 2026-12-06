"""Prepare the source shared by the compiler and the release archive.
[INPUT] Resolved build.json, verified upstream Git checkout and branding recipe.
[OUTPUT] An auditable source tree. [POS] Runs before any compiler or signing step.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
from urllib.request import urlopen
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
    selected_version = build['ref'].removeprefix('v')
    if re.fullmatch(r'\d+\.\d+\.\d+', selected_version) and selected_version != match[1]:
        raise ValueError('Upstream tag and source version differ')
    for patch in sorted(Path('patches').glob('*.patch')):
        run('git','-C',src,'apply','--check',patch.resolve())
        run('git','-C',src,'apply',patch.resolve())
    run(sys.executable,'scripts/identity.py',src,'--source-version',build['upstreamVersion'])
    run(sys.executable,'scripts/linux.py',src)
    run(sys.executable,'scripts/assets.py',src)
    run(sys.executable,'scripts/updates.py',src,build['channel'],'--source-version',build['upstreamVersion'])
    pubspec.write_text(re.sub(pattern,f"version: {build['version']}+{build['build']}",pubspec.read_text(),count=1))
    run('git','-C',core,'diff','--exit-code','HEAD')
    font_url = 'https://raw.githubusercontent.com/openharmony/utils_system_resources/4d96c1c7158103732b687e9ea47f4454f6df3ea4/fonts/HarmonyOS_Sans_SC_Regular.ttf'
    with urlopen(font_url, timeout=60) as response:
        font = response.read()
    if hashlib.sha256(font).hexdigest() != '8b193c486e7fd959598d209e3974b5f3838f07384239a9f4d05d45d06e6116ae':
        raise ValueError('HarmonyOS font differs from the licensed original')
    font_dir = src/'assets/fonts'
    (font_dir/'HarmonyOS_Sans_SC_Regular.ttf').write_bytes(font)
    for notice in Path('licenses').iterdir():
        if notice.name != 'AGENTS.md' and notice.suffix in ('.md', '.txt'):
            shutil.copyfile(notice, font_dir/notice.name)
    about = src/'lib/meowx/pages/me/settings_rows.dart'
    text = about.read_text()
    caption = 'GPL-3.0 · 基于 Bettbox / FlClash / mihomo'
    if text.count(caption) != 1: raise ValueError('Missing open-source notice')
    about.write_text(text.replace(caption, caption + ' · 字体 HarmonyOS Sans'))
    recipe = src/'customization'
    recipe.mkdir()
    for n in ['.github','branding','config','licenses','scripts','patches','LICENSE','upstream.lock','README.md']:
        p=Path(n)
        if p.is_dir(): shutil.copytree(p,recipe/n,ignore=shutil.ignore_patterns('AGENTS.md', '__pycache__'))
        elif p.is_file(): shutil.copyfile(p,recipe/n)
    (recipe/'build.json').write_text(json.dumps(build,indent=2)+'\n')
    shutil.copyfile('licenses/Wintun.txt',src/'windows/packaging/exe/Wintun-LICENSE.txt')


if __name__ == '__main__':
    main()
