#!/usr/bin/env python3
"""[INPUT]: depends on an untouched MeowX source tree and config/branding.json.
[OUTPUT]: binds the updater to the configured CDN, decodes its manifest and displays versioned release notes.
[POS]: build-time source adapter for the MeowX-Custom release pipeline.
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin, urlsplit


ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "branding.json"
PACKAGE_NAME = "MeowX"
CHANNELS = ("stable", "beta")


class AdaptationError(RuntimeError):
    pass


def configured_upstream_version() -> str:
    try:
        raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise AdaptationError(f"cannot read {CONFIG_PATH}: {exc}") from exc
    version = raw.get("sourceVersion") if isinstance(raw, dict) else None
    if not isinstance(version, str) or not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise AdaptationError(f"{CONFIG_PATH}: sourceVersion must be a semantic version")
    return version


EXPECTED_UPSTREAM_VERSION = configured_upstream_version()


@dataclass(frozen=True)
class Branding:
    repository_url: str
    owner: str
    repository_name: str
    package_name: str
    update_url: str | None

    @property
    def slug(self) -> str:
        return f"{self.owner}/{self.repository_name}"


def _require_string(data: dict[str, object], key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise AdaptationError(f"{CONFIG_PATH}: {key} must be a non-empty string")
    return value.strip()


def _parse_repository(value: str) -> tuple[str, str, str]:
    parsed = urlsplit(value)
    try:
        port = parsed.port
    except ValueError as exc:
        raise AdaptationError("repository contains an invalid port") from exc
    if (
        parsed.scheme != "https"
        or parsed.hostname != "github.com"
        or parsed.username is not None
        or parsed.password is not None
        or port not in (None, 443)
        or parsed.query
        or parsed.fragment
    ):
        raise AdaptationError("repository must be a full HTTPS github.com URL")
    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) != 2:
        raise AdaptationError("repository must identify one GitHub owner and repository")
    owner, repository_name = parts
    if repository_name.endswith(".git"):
        repository_name = repository_name[:-4]
    component = re.compile(r"^[A-Za-z0-9_.-]+$")
    if not owner or not repository_name or not component.fullmatch(owner) or not component.fullmatch(repository_name):
        raise AdaptationError("repository contains an invalid GitHub owner or repository name")
    return f"https://github.com/{owner}/{repository_name}", owner, repository_name


def _validate_manifest_url(value: str, channel: str) -> str:
    unknown_fields = re.findall(r"\{([^{}]+)\}", value)
    if any(field != "channel" for field in unknown_fields) or value.count("{") != value.count("}"):
        raise AdaptationError("updateUrl supports only the {channel} placeholder")
    expanded = value.replace("{channel}", channel)
    if "{" in expanded or "}" in expanded:
        raise AdaptationError("updateUrl contains an invalid placeholder")
    parsed = urlsplit(expanded)
    try:
        port = parsed.port
    except ValueError as exc:
        raise AdaptationError("updateUrl contains an invalid port") from exc
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or port not in (None, 443)
        or parsed.query
        or parsed.fragment
    ):
        raise AdaptationError("updateUrl must be an HTTPS URL without credentials, query, or fragment")
    return expanded


def load_branding(path: Path = CONFIG_PATH) -> Branding:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise AdaptationError(f"missing branding config: {path}") from exc
    except json.JSONDecodeError as exc:
        raise AdaptationError(f"invalid JSON in {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise AdaptationError(f"{path}: top-level value must be an object")
    repository_url, owner, repository_name = _parse_repository(_require_string(raw, "repository"))
    package_name = _require_string(raw, "packageName")
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*', package_name):
        raise AdaptationError(f"packageName must be {PACKAGE_NAME}")
    update_url = raw.get("updateUrl")
    if update_url is not None and not isinstance(update_url, str):
        raise AdaptationError("updateUrl must be a string when present")
    return Branding(
        repository_url=repository_url,
        owner=owner,
        repository_name=repository_name,
        package_name=package_name,
        update_url=update_url.strip() or None if isinstance(update_url, str) else None,
    )


def manifest_url(branding: Branding, channel: str) -> str:
    if channel not in CHANNELS:
        raise AdaptationError(f"channel must be one of: {', '.join(CHANNELS)}")
    if branding.update_url:
        return _validate_manifest_url(branding.update_url, channel)
    if channel == "stable":
        return f"{branding.repository_url}/releases/latest/download/latest.json"
    return (
        f"https://raw.githubusercontent.com/{branding.owner}/"
        f"{branding.repository_name}/channels/beta/latest.json"
    )


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise AdaptationError(f"missing upstream file: {path}") from exc


def _write_if_changed(path: Path, content: str) -> bool:
    if _read(path) == content:
        return False
    path.write_text(content, encoding="utf-8")
    return True


def _replace_once(text: str, pattern: str, replacement: str, label: str) -> str:
    updated, count = re.subn(pattern, lambda _: replacement, text, count=1, flags=re.MULTILINE)
    if count != 1:
        raise AdaptationError(f"could not locate {label} in upstream v{EXPECTED_UPSTREAM_VERSION}")
    return updated


def _replace_region(text: str, start: str, end: str, replacement: str, label: str) -> str:
    start_at = text.find(start)
    end_at = text.find(end, start_at + len(start)) if start_at >= 0 else -1
    if start_at < 0 or end_at < 0:
        raise AdaptationError(f"could not locate {label} in upstream v{EXPECTED_UPSTREAM_VERSION}")
    return text[:start_at] + replacement.rstrip() + "\n\n" + text[end_at:]


def _dart_string(value: str) -> str:
    return value.replace("\\", "\\\\").replace("'", "\\'").replace("$", "\\$")


def _check_source(source: Path) -> None:
    if not source.is_dir():
        raise AdaptationError(f"SOURCE is not a directory: {source}")
    pubspec = _read(source / "pubspec.yaml")
    match = re.search(r"^version:\s*([^+\s]+)", pubspec, re.MULTILINE)
    found = match.group(1) if match else "unknown"
    if found != EXPECTED_UPSTREAM_VERSION:
        raise AdaptationError(f"expected upstream v{EXPECTED_UPSTREAM_VERSION}, found {found}")


def _adapt_constants(source: Path, branding: Branding, channel: str) -> bool:
    path = source / "lib" / "common" / "constant.dart"
    text = _read(path)
    values = {
        "repository": branding.slug,
        "updateManifestUrl": manifest_url(branding, channel),
        "downloadPageUrl": f"{branding.repository_url}/releases",
    }
    for name, value in values.items():
        pattern = rf"^const {re.escape(name)} = '[^'\n]*';$"
        text = _replace_once(text, pattern, f"const {name} = '{_dart_string(value)}';", name)
    return _write_if_changed(path, text)


def _adapt_manifest_trust(source: Path) -> bool:
    path = source / "lib" / "meowx" / "update" / "update_manifest.dart"
    text = _read(path).replace("show updateManifestUrl;", "show repository, updateManifestUrl;")
    block = r"""// MeowX-Custom updater trust policy.
final _updateManifest = Uri.parse(updateManifestUrl);
final _updateHost = _updateManifest.host.toLowerCase();
final _cdnPackagePath = RegExp(r'/(beta|stable)/latest\.json$').hasMatch(_updateManifest.path)
    ? _updateManifest.resolve('../releases/').path
    : null;
const _repositoryDownloadPath = '/$repository/releases/download/';
const _githubRedirectHosts = {
  'objects.githubusercontent.com',
  'release-assets.githubusercontent.com',
  'github-releases.githubusercontent.com',
};

bool _isSecureUpdateUri(Uri? uri) {
  if (uri == null || uri.scheme != 'https' || uri.userInfo.isNotEmpty) return false;
  if (uri.hasPort && uri.port != 443) return false;
  return true;
}

bool _isCdnPackage(Uri uri) {
  final prefix = _cdnPackagePath;
  if (prefix == null || uri.host.toLowerCase() != _updateHost ||
      _updateHost == 'raw.githubusercontent.com' || _updateHost == 'github.com') {
    return false;
  }
  return uri.path.startsWith(prefix) &&
      RegExp(r'^v[0-9]+\.[0-9]+\.[0-9]+(-beta)?/[A-Za-z0-9][A-Za-z0-9._-]*\.(exe|apk|deb|AppImage|zip)$')
          .hasMatch(uri.path.substring(prefix.length)) &&
      !uri.hasQuery && !uri.hasFragment;
}

/// Accept only package URLs from the configured CDN or this repository's releases.
bool isTrustedUpdateUrl(String url) {
  final uri = Uri.tryParse(url);
  if (!_isSecureUpdateUri(uri)) return false;
  final trustedUri = uri!;
  return _isCdnPackage(trustedUri) ||
      (trustedUri.host.toLowerCase() == 'github.com' &&
          trustedUri.path.startsWith(_repositoryDownloadPath));
}

/// Network responses may end at the manifest host or a documented GitHub release host.
bool isTrustedUpdateResponseUri(Uri? uri) {
  if (!_isSecureUpdateUri(uri)) return false;
  final trustedUri = uri!;
  final host = trustedUri.host.toLowerCase();
  if (host == 'github.com') return trustedUri.path.startsWith(_repositoryDownloadPath);
  return (host == _updateHost &&
          (_cdnPackagePath == null || host == 'raw.githubusercontent.com' ||
              trustedUri.path == _updateManifest.path || _isCdnPackage(trustedUri))) ||
      _githubRedirectHosts.contains(host);
}
"""
    start = (
        "// MeowX-Custom updater trust policy."
        if "// MeowX-Custom updater trust policy." in text
        else "final _updateHost"
    )
    text = _replace_region(text, start, "/// 从平台条目的 files", block, "updater host policy")
    return _write_if_changed(path, text)


def _adapt_strict_client(source: Path) -> bool:
    path = source / "lib" / "meowx" / "update" / "update_http.dart"
    text = _read(path)
    import_line = "import 'update_manifest.dart';"
    if import_line not in text:
        anchor = "import 'package:dio/io.dart';"
        if anchor not in text:
            raise AdaptationError("could not locate Dio imports in update_http.dart")
        text = text.replace(anchor, f"{anchor}\n\n{import_line}", 1)
    function = """Dio strictUpdateDio() {
  final dio = Dio(BaseOptions(headers: {'User-Agent': browserUa}));
  dio.httpClientAdapter = IOHttpClientAdapter(createHttpClient: strictHttpClient);
  dio.interceptors.add(
    InterceptorsWrapper(
      onResponse: (response, handler) {
        for (final redirect in response.redirects) {
          if (!isTrustedUpdateResponseUri(redirect.location)) {
            handler.reject(
              DioException(
                requestOptions: response.requestOptions,
                response: response,
                type: DioExceptionType.badResponse,
                error: 'Untrusted update redirect: ${redirect.location}',
              ),
            );
            return;
          }
        }
        if (!isTrustedUpdateResponseUri(response.realUri)) {
          handler.reject(
            DioException(
              requestOptions: response.requestOptions,
              response: response,
              type: DioExceptionType.badResponse,
              error: 'Untrusted update response: ${response.realUri}',
            ),
          );
          return;
        }
        handler.next(response);
      },
    ),
  );
  return dio;
}
"""
    function_at = text.find("Dio strictUpdateDio() {")
    if function_at < 0:
        raise AdaptationError(
            f"could not locate strictUpdateDio in upstream v{EXPECTED_UPSTREAM_VERSION}"
        )
    text = text[:function_at] + function
    return _write_if_changed(path, text)


def _adapt_release_notes(source: Path) -> list[str]:
    request = "lib/common/request.dart"
    controller = "lib/controller.dart"
    changed = []
    request_path = source / request
    text = _read(request_path)
    if "final data = jsonDecode(response.data ?? '');" not in text:
        text = _replace_region(
            text,
            "      final response = await _updateDio.get(\n",
            "      final platform = system.isAndroid",
            """      // Some CDN responses serve the JSON manifest as text/plain.
      final response = await _updateDio.get<String>(
        '$updateManifestUrl?t=$t',
        options: Options(responseType: ResponseType.plain),
      );
      final data = jsonDecode(response.data ?? '');
      if (data is! Map || data['platforms'] is! Map) {
        throw const FormatException('Invalid update manifest');
      }
""",
            "update manifest response",
        )
        text = _replace_once(
            text,
            r"^      if \(data is! Map \|\| platform == null\) return null;$",
            "      if (platform == null) return null;",
            "update platform guard",
        )
    if "      final releaseNotes = <String, List<String>>{};" not in text:
        text = _replace_once(text, r"^        'body': '',$", "        'changes': releaseNotes,", "update notes field")
        anchor = "      const builtSuffix = String.fromEnvironment('APP_ASSET_SUFFIX');"
        notes = r"""      final releaseNotes = <String, List<String>>{};
      final changes = data['changes'];
      if (changes is List) {
        final versionPattern = RegExp(r'^\d+\.\d+\.\d+$');
        for (final change in changes.whereType<Map>()) {
          final version = change['version'];
          final items = change['items'];
          if (version is! String || !versionPattern.hasMatch(version) ||
              items is! List ||
              utils.compareVersions(version, globalState.packageInfo.version) <= 0 ||
              utils.compareVersions(version, remoteVersion) > 0) {
            continue;
          }
          final notes = items.whereType<String>().where((item) => item.trim().isNotEmpty).toList();
          if (notes.isNotEmpty) releaseNotes[version] = notes;
        }
      }
"""
        text = _replace_once(text, rf"^{re.escape(anchor)}$", notes + anchor, "update notes parser")
    if _write_if_changed(request_path, text):
        changed.append(request)

    controller_path = source / controller
    text = _read(controller_path)
    if "      final releaseNotes = data['changes']" not in text:
        text = _replace_once(
            text, r"^      final body = data\['body'\];\n      final submits = utils\.parseReleaseBody\(body\);$",
            "      final releaseNotes = data['changes'] as Map<String, List<String>>;", "update notes in the controller",
        )
        text = _replace_once(
            text, r"^            for \(final submit in submits\)\n[^\n]+$",
            """            for (final release in releaseNotes.entries) ...[
              TextSpan(text: '\\nv${release.key}\\n', style: textTheme.titleSmall),
              for (final note in release.value)
                TextSpan(text: '• $note\\n', style: textTheme.bodyMedium),
            ],""", "update notes in the dialog",
        )
        if _write_if_changed(controller_path, text):
            changed.append(controller)
    return changed


def _adapt_update_tests(source: Path, branding: Branding, channel: str) -> int:
    test_dir = source / "test" / "meowx" / "update"
    if not test_dir.is_dir():
        raise AdaptationError(f"missing upstream updater tests: {test_dir}")
    release_base = f"{branding.repository_url}/releases/download/v0.1.3/"
    release_base_443 = f"https://github.com:443/{branding.slug}/releases/download/v0.1.3/"
    cdn_tests = ""
    if branding.update_url:
        manifest = _validate_manifest_url(branding.update_url, channel)
        if re.search(r"/(beta|stable)/latest\.json$", urlsplit(manifest).path):
            cdn_package = urljoin(manifest, "../releases/v1.0.11-beta/MeowX-1.0.11-windows-amd64-setup.exe")
            cdn_outside = urljoin(manifest, "../rules_list/MeowX-1.0.11-windows-amd64-setup.exe")
            cdn_tests = (
                f"      expect(isTrustedUpdateUrl('{_dart_string(cdn_package)}'), isTrue);\n"
                f"      expect(isTrustedUpdateUrl('{_dart_string(cdn_outside)}'), isFalse);\n"
                f"      expect(isTrustedUpdateResponseUri(Uri.parse('{_dart_string(cdn_outside)}')), isFalse);\n"
            )
    changed = 0
    for path in sorted(test_dir.glob("*_test.dart")):
        text = _read(path)
        updated = text.replace("https://dl.miaomiaowux.com:443/meowx/", release_base_443)
        updated = updated.replace("https://dl.miaomiaowux.com/meowx/", release_base)
        updated = updated.replace("startsWith('https://dl.miaomiaowux.com/')", "startsWith('https://github.com/')")
        if path.name == "android_updater_test.dart" and "dio: Dio()," not in updated:
            updated = updated.replace("import 'dart:math';", "import 'dart:math';\nimport 'package:dio/dio.dart';")
            updated = updated.replace("    isTrusted: (_) => true,", "    dio: Dio(),\n    isTrusted: (_) => true,")
        if path.name == "windows_updater_test.dart":
            updated = re.sub(r"(downloadUpdateFile\(_fileFor\([^\n]*?\), )dir:", r"\1dio: Dio(), dir:", updated)
        marker = "      // MeowX-Custom GitHub redirect policy.\n"
        if path.name == "update_manifest_test.dart" and marker not in updated:
            anchor = (
                "      expect(isTrustedUpdateUrl("
                f"'{release_base_443}windows/a.exe'), isTrue);\n"
            )
            if anchor not in updated:
                raise AdaptationError("could not locate updater URL assertions in upstream tests")
            assertions = marker + (
                "      expect(isTrustedUpdateUrl("
                "'https://github.com/other/repository/releases/download/v1/a.exe'), isFalse);\n"
                "      expect(isTrustedUpdateResponseUri(Uri.parse("
                "'https://release-assets.githubusercontent.com/github-production-release-asset/a.exe')), isTrue);\n"
                "      expect(isTrustedUpdateResponseUri(Uri.parse("
                "'https://evil.example/a.exe')), isFalse);\n"
            )
            updated = updated.replace(anchor, anchor + assertions + cdn_tests, 1)
        if updated != text:
            path.write_text(updated, encoding="utf-8")
            changed += 1
    return changed


def adapt(source: Path, channel: str, branding: Branding) -> list[str]:
    _check_source(source)
    changed: list[str] = []
    if _adapt_constants(source, branding, channel):
        changed.append("lib/common/constant.dart")
    if _adapt_manifest_trust(source):
        changed.append("lib/meowx/update/update_manifest.dart")
    if _adapt_strict_client(source):
        changed.append("lib/meowx/update/update_http.dart")
    changed.extend(_adapt_release_notes(source))
    test_count = _adapt_update_tests(source, branding, channel)
    if test_count:
        changed.append(f"test/meowx/update ({test_count} files)")
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(
        description=f"Adapt MeowX v{EXPECTED_UPSTREAM_VERSION} updater for MeowX-Custom"
    )
    parser.add_argument("source", type=Path, metavar="SOURCE")
    parser.add_argument("channel", choices=CHANNELS, metavar="CHANNEL")
    args = parser.parse_args()
    try:
        branding = load_branding()
        changed = adapt(args.source.resolve(), args.channel, branding)
    except (AdaptationError, OSError) as exc:
        parser.error(str(exc))
    result = ", ".join(changed) if changed else "already adapted"
    print(f"Updater channel {args.channel}: {manifest_url(branding, args.channel)}")
    print(f"Updated: {result}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
