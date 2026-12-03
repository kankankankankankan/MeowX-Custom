#!/usr/bin/env python3
"""[INPUT]: Release assets, build plan notes and config/branding.json.
[OUTPUT]: DIST/latest.json with package hashes, release notes and the compiled update URL.
[POS]: release manifest generator for stable and beta GitHub channels.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from urllib.parse import quote

from updates import AdaptationError, Branding, CHANNELS, load_branding, manifest_url


ASSET_PATTERNS = {
    "android": (
        (re.compile(r"^(arm64-v8a|armeabi-v7a|x86_64|universal)\.apk$"), "apk"),
    ),
    "windows": (
        (re.compile(r"^(amd64|arm64)-setup\.exe$"), "setup"),
        (re.compile(r"^(amd64|arm64)-portable\.zip$"), "portable"),
    ),
    "linux": (
        (re.compile(r"^(amd64|arm64)\.deb$"), "deb"),
        (re.compile(r"^(amd64|arm64)\.AppImage$"), "appimage"),
    ),
}


def file_metadata(path: Path) -> tuple[int, str]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
            size += len(chunk)
    if size == 0:
        raise AdaptationError(f"release asset is empty: {path.name}")
    return size, digest.hexdigest()


def _classify(name: str, package_name: str, version: str) -> dict[str, str] | None:
    prefix = f"{package_name}-{version}-"
    if not name.startswith(prefix):
        return None
    remainder = name[len(prefix) :]
    remainder = remainder.removeprefix("testkey-")
    platform, separator, asset = remainder.partition("-")
    if not separator or platform not in ASSET_PATTERNS:
        return None
    for pattern, kind in ASSET_PATTERNS[platform]:
        match = pattern.fullmatch(asset)
        if match:
            return {"platform": platform, "arch": match.group(1), "kind": kind}
    return None


def _release_time() -> str:
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    if epoch is not None:
        try:
            value = dt.datetime.fromtimestamp(int(epoch), tz=dt.timezone.utc)
        except (ValueError, OverflowError) as exc:
            raise AdaptationError("SOURCE_DATE_EPOCH must be a valid Unix timestamp") from exc
    else:
        value = dt.datetime.now(dt.timezone.utc)
    return value.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _asset_url(branding: Branding, tag: str, name: str) -> str:
    return f"{branding.repository_url}/releases/download/{quote(tag, safe='')}/{quote(name, safe='')}"


def collect_assets(dist: Path, version: str, tag: str, branding: Branding) -> dict[str, list[dict[str, object]]]:
    expected_prefix = f"{branding.package_name}-"
    entries: dict[str, list[dict[str, object]]] = {}
    seen: set[str] = set()
    for path in sorted(dist.rglob("*")):
        if not path.is_file() or path.name == "latest.json":
            continue
        info = _classify(path.name, branding.package_name, version)
        if info is None:
            if path.name.startswith(expected_prefix) and re.search(r"-(android|windows|linux)-", path.name):
                raise AdaptationError(f"unrecognized or wrong-version release asset: {path.name}")
            continue
        if path.is_symlink():
            raise AdaptationError(f"release asset must not be a symlink: {path}")
        if path.name in seen:
            raise AdaptationError(f"duplicate release asset name: {path.name}")
        seen.add(path.name)
        size, sha256 = file_metadata(path)
        entry: dict[str, object] = {
            "kind": info["kind"],
            "arch": info["arch"],
            "name": path.name,
            "url": _asset_url(branding, tag, path.name),
            "size": size,
            "sha256": sha256,
        }
        entries.setdefault(info["platform"], []).append(entry)
    for files in entries.values():
        files.sort(key=lambda item: str(item["name"]))
    required = {
        f"{branding.package_name}-{version}-windows-amd64-setup.exe",
        f"{branding.package_name}-{version}-android-arm64-v8a.apk",
    }
    if f"{branding.package_name}-{version}-testkey-android-arm64-v8a.apk" in seen:
        required.discard(f"{branding.package_name}-{version}-android-arm64-v8a.apk")
    missing = sorted(required - seen)
    if missing:
        raise AdaptationError("missing required release assets: " + ", ".join(missing))
    return entries


def build_manifest(
    dist: Path,
    version: str,
    build: str,
    tag: str,
    channel: str,
    branding: Branding,
    notes: list[str],
    history: list[dict[str, object]],
) -> dict[str, object]:
    if not dist.is_dir():
        raise AdaptationError(f"DIST is not a directory: {dist}")
    if not version.strip() or not build.strip() or not tag.strip():
        raise AdaptationError("VERSION, BUILD, and TAG must be non-empty")
    if channel not in CHANNELS:
        raise AdaptationError(f"CHANNEL must be one of: {', '.join(CHANNELS)}")
    if any(character in tag for character in "\r\n\0"):
        raise AdaptationError("TAG contains a control character")
    released_at = _release_time()
    assets = collect_assets(dist, version.strip(), tag.strip(), branding)
    platforms = {
        platform: {
            "version": version.strip(),
            "build": build.strip(),
            "releasedAt": released_at,
            "files": assets[platform],
        }
        for platform in sorted(assets)
    }
    return {
        "channel": channel,
        "platforms": platforms,
        "updatedAt": released_at,
        "updateUrl": manifest_url(branding, channel),
        "changes": [{"version": version.strip(), "items": notes}, *history],
    }


def write_manifest(path: Path, manifest: dict[str, object]) -> None:
    content = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.chmod(0o644)
        temporary.replace(path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate a secure MeowX-Custom release manifest")
    parser.add_argument("dist", type=Path, metavar="DIST")
    parser.add_argument("version", metavar="VERSION")
    parser.add_argument("build", metavar="BUILD")
    parser.add_argument("tag", metavar="TAG")
    parser.add_argument("channel", choices=CHANNELS, metavar="CHANNEL")
    parser.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args()
    try:
        branding = load_branding()
        dist = args.dist.resolve()
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
        if (plan["version"], plan["tag"], plan["channel"]) != (args.version, args.tag, args.channel):
            raise AdaptationError("build plan does not match the release")
        notes = plan["notes"]
        if not isinstance(notes, list) or not notes or any(not isinstance(note, str) or not note.strip() for note in notes):
            raise AdaptationError("build plan must include non-empty release notes")
        manifest = build_manifest(dist, args.version, args.build, args.tag, args.channel, branding, notes, plan["history"])
        output = dist / "latest.json"
        write_manifest(output, manifest)
    except (AdaptationError, OSError) as exc:
        parser.error(str(exc))
    file_count = sum(len(platform["files"]) for platform in manifest["platforms"].values())
    print(f"Wrote {output} with {file_count} release assets")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
