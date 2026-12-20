"""Resolve official upstream releases and derive a reproducible build identity.
[INPUT] Published upstream releases, tracked customization tree and published channel state.
[OUTPUT] Build identity and release notes in build.json, plus Actions outputs and summary.
[POS] First stage of the build workflow.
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
BUILD_PATHS = ('.github/workflows', 'branding', 'config', 'scripts', 'licenses', 'patches', 'upstream.lock', 'LICENSE')

CUSTOM_CHANGE_LABELS = {
    '修复 Windows 安装测试退出码': '修复 Windows 安装测试误报并记录迁移、启动和卸载结果',
    '修复 Windows 静默卸载和 Linux 深链测试': '修复 Windows 静默卸载并保留用户数据，修正 Linux 深链冒烟测试',
    'Configure Flutter Linux directly on runners': '修复 Linux Runner 的 Flutter 配置',
    'Split Windows build steps for diagnostics': '拆分 Windows 构建步骤以便定位问题',
    'Fix Linux package path replacement count': '修复 Linux 软件包路径替换数量',
    'Align MeowX identities and harden Linux builds': '统一 MeowX 标识并增强 Linux 构建',
    'Fix Windows migration and Linux smoke checks': '修复 Windows 迁移和 Linux 冒烟测试',
    'Fix Windows migration path separators': '修复 Windows 迁移路径分隔符',
    'Exercise legacy Windows install migration path': '增加旧版 Windows 安装迁移验证',
    'Fix panel origin source replacement': '修复面板地址源码替换',
    'Track upstream v0.6.6 and preserve Windows migration': '跟踪上游 v0.6.6 并保留 Windows 迁移',
    'Keep panel sign-in origin private': '保持面板登录地址私有',
    'Keep development instructions local [skip ci]': '保留本地开发说明',
}


def localize_custom_note(note):
    if not isinstance(note, str) or not note.startswith('定制 · '):
        return note
    subject = note.removeprefix('定制 · ')
    return '定制 · ' + CUSTOM_CHANGE_LABELS.get(subject, '更新定制配置与构建流程')


def localize_history(history):
    if not isinstance(history, list):
        return history
    localized = []
    for entry in history:
        if isinstance(entry, dict) and isinstance(entry.get('items'), list):
            item_copy = dict(entry)
            item_copy['items'] = [localize_custom_note(item) for item in entry['items']]
            localized.append(item_copy)
        else:
            localized.append(entry)
    return localized


def command(*args):
    return subprocess.check_output(args, text=True).strip()


def release_metadata(tag, repo):
    body = command('gh', 'release', 'view', tag, '--repo', repo, '--json', 'body', '--jq', '.body')
    match = re.search(r'<!--\s*build-metadata=(\{.*?\})\s*-->', body, re.DOTALL)
    if match:
        return json.loads(match.group(1))
    try:
        return json.loads(command('gh', 'release', 'download', tag, '--repo', repo,
                                  '--pattern', 'build.json', '--output', '-'))
    except subprocess.CalledProcessError as exc:
        raise ValueError(f'Release {tag} has no build metadata') from exc


def api(path):
    return json.loads(command('gh', 'api', path))


def upstream_version(ref):
    match = re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)', ref)
    return tuple(map(int, match.groups())) if match else None


def latest_upstream_release():
    releases = api(f'repos/{UPSTREAM}/releases?per_page=100')
    candidates = [(upstream_version(r['tag_name']), r['tag_name']) for r in releases
                  if not r['draft'] and not r['prerelease'] and upstream_version(r['tag_name'])]
    if not candidates:
        raise ValueError('No published stable upstream releases found')
    return max(candidates)[1]


def release_notes(previous, ref, sha):
    if previous is None:
        return [f'首次发布此渠道，基于上游 MeowX {ref}。']

    notes = []
    if previous['sha'] != sha:
        compare = api(f"repos/{UPSTREAM}/compare/{previous['sha']}...{sha}")
        if compare['status'] == 'ahead':
            notes.append(f"上游 MeowX 从 {previous['ref']} 更新到 {ref}。")
            notes.extend('上游 · ' + commit['commit']['message'].splitlines()[0]
                         for commit in compare['commits'] if commit['commit']['message'].strip())
            omitted = compare['total_commits'] - len(compare['commits'])
            if omitted > 0:
                notes.append(f'另有 {omitted} 条上游提交，详见 GitHub 版本对比。')
        else:
            notes.append(f"上游 MeowX 从 {previous['ref']} 切换到 {ref}。")
    recipe = previous['recipe']
    if not re.fullmatch('[a-f0-9]{40}', recipe):
        raise ValueError('Invalid recipe SHA in release')
    notes.extend(localize_custom_note('定制 · ' + subject) for subject in
                 command('git', 'log', '--first-parent', '--format=%s', f'{recipe}..HEAD', '--', *BUILD_PATHS).splitlines())
    return list(dict.fromkeys(notes)) or ['使用相同源码重新构建安装包。']


def main():
    brand = json.loads(Path('config/branding.json').read_text())
    channel = os.getenv('CHANNEL') or brand['channel']
    if channel not in ('stable', 'beta'):
        raise ValueError('Invalid channel')
    ref = os.getenv('UPSTREAM_REF')
    automatic = not ref
    if not ref:
        ref = latest_upstream_release()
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
    tree = command('git', 'ls-tree', 'HEAD', '--', *BUILD_PATHS)
    fingerprint = hashlib.sha256(f'{sha}\n{tree}\n{channel}'.encode()).hexdigest()
    releases = json.loads(command('gh', 'release', 'list', '--repo', repo, '--limit', '100', '--json', 'tagName,isDraft,isPrerelease'))
    latest = next((r for r in releases if not r['isDraft'] and r['isPrerelease'] == (channel == 'beta')), None)
    required = True
    previous = None
    if latest:
        previous = release_metadata(latest['tagName'], repo)
        if previous['sha'] == sha and previous['channel'] == channel:
            if previous['fingerprint'] == fingerprint:
                required = False
            else:
                # A change limited to release detection does not affect compiled packages.
                commit = previous['recipe']
                if not re.fullmatch('[a-f0-9]{40}', commit): raise ValueError('Invalid recipe SHA in release')
                result = subprocess.run(['git', 'diff', '--quiet', commit, 'HEAD', '--', *BUILD_PATHS, ':(exclude)scripts/plan.py'])
                if result.returncode not in (0, 1): raise RuntimeError('Cannot compare release recipes')
                required = result.returncode == 1
    required = required or os.getenv('FORCE') == 'true'
    waiting_for_release = bool(automatic and previous and upstream_version(previous['ref'])
                               and upstream_version(ref) < upstream_version(previous['ref']))
    if waiting_for_release:
        required = False
    n = int(os.environ['GITHUB_RUN_NUMBER'])
    version = f'1.0.{n}'
    data = dict(ref=ref, sha=sha, channel=channel, fingerprint=fingerprint, build=n, version=version,
                tag=f'v{version}' + ('-beta' if channel == 'beta' else ''), recipe=command('git','rev-parse','HEAD'),
                required=str(required).lower())
    notes = release_notes(previous, ref, sha) if required else []
    history = []
    if required and latest:
        manifest = json.loads(command('gh', 'release', 'download', latest['tagName'], '--repo', repo,
                                      '--pattern', 'latest.json', '--output', '-'))
        history = localize_history(manifest.get('changes', []))
    plan = dict(data, notes=notes, history=history)
    Path('build.json').write_text(json.dumps(plan, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(data, indent=2))
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as summary:
            summary.write(f"## 上游检查结果\n\n选中版本 `{ref}`，提交 `{sha}`。\n\n")
            if waiting_for_release:
                summary.write(f"已发布安装包基于 `{previous['ref']}`，等待上游正式 Release 达到该版本或更高版本，本次跳过编译。\n")
            elif required:
                summary.write(f"将编译并发布 `{data['tag']}`。\n\n")
                summary.writelines(f'- {note}\n' for note in notes)
            else:
                summary.write('上游源码与已发布安装包一致，构建配置没有影响安装包的变化，本次跳过编译。\n')
    if 'GITHUB_OUTPUT' in os.environ:
        with open(os.environ['GITHUB_OUTPUT'], 'a') as out:
            for k,v in data.items(): print(f'{k}={v}', file=out)


if __name__ == '__main__':
    main()
