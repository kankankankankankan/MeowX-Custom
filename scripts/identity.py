#!/usr/bin/env python3
"""[INPUT]: reads config/branding.json and an untouched MeowX v0.6.6 source tree.
[OUTPUT]: applies platform identities and adapts Windows and Linux packaging.
[POS]: the fail-closed identity adapter; asset generation and updater adaptation remain separate pipeline stages.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


class IdentityError(RuntimeError):
    pass


ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "branding.json"


@dataclass(frozen=True)
class Brand:
    source_version: str
    display_name: str
    internal_name: str
    brand_name: str
    package_name: str
    logo: Path
    repository: str
    repository_slug: str
    channel: str
    update_url: str
    primary_hex: str
    primary_argb: str
    icon_background: str
    login_scheme: str
    import_schemes: tuple[str, str]
    android_application_id: str
    android_widget_prefix: str
    windows_legacy_installer_app_id: str
    windows_legacy_internal_names: tuple[str, ...]
    linux_application_id: str
    linux_binary_name: str
    linux_package_name: str
    linux_desktop_file: str
    linux_icon_name: str

    @property
    def dev_internal_name(self) -> str:
        return f"{self.internal_name}Dev"

    @property
    def core_name(self) -> str:
        return f"{self.internal_name}Core"

    @property
    def dev_core_name(self) -> str:
        return f"{self.dev_internal_name}Core"

    @property
    def helper_name(self) -> str:
        return f"{self.internal_name}HelperService"

    @property
    def dev_helper_name(self) -> str:
        return f"{self.dev_internal_name}HelperService"

    @property
    def pipe_name(self) -> str:
        return rf"\\.\pipe\{self.internal_name}.Helper"


def require_object(value: Any, name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise IdentityError(f"{name} must be an object")
    return value


def require_string(obj: dict[str, Any], key: str, *, allow_empty: bool = False) -> str:
    value = obj.get(key)
    if not isinstance(value, str) or (not allow_empty and not value.strip()):
        raise IdentityError(f"{key} must be a {'string' if allow_empty else 'non-empty string'}")
    return value


def require_identifier(value: str, name: str, pattern: str) -> str:
    if re.fullmatch(pattern, value) is None:
        raise IdentityError(f"invalid {name}: {value!r}")
    return value


def load_brand() -> Brand:
    try:
        raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise IdentityError(f"cannot read {CONFIG_PATH}: {exc}") from exc
    data = require_object(raw, "branding config")
    colors = require_object(data.get("colors"), "colors")
    links = require_object(data.get("links"), "links")
    panel = require_object(data.get("panel"), "panel")
    features = require_object(data.get("features"), "features")
    android = require_object(data.get("android"), "android")
    windows = require_object(data.get("windows"), "windows")
    linux = require_object(data.get("linux"), "linux")

    repository = require_string(data, "repository")
    parsed_repository = urlparse(repository)
    repository_parts = parsed_repository.path.strip("/").split("/")
    if parsed_repository.scheme != "https" or parsed_repository.netloc != "github.com" or len(repository_parts) != 2:
        raise IdentityError("repository must be an https://github.com/<owner>/<repo> URL")

    primary_hex = require_string(colors, "primary").upper()
    icon_background = require_string(colors, "iconBackground").upper()
    for name, value in (("colors.primary", primary_hex), ("colors.iconBackground", icon_background)):
        if re.fullmatch(r"#[0-9A-F]{6}", value) is None:
            raise IdentityError(f"{name} must use #RRGGBB")

    import_schemes = links.get("importSchemes")
    if import_schemes != ["clash", "clashmeta"]:
        raise IdentityError("links.importSchemes must preserve clash and clashmeta compatibility")
    if any(type(value) is not bool for value in features.values()):
        raise IdentityError("feature switches must be boolean")

    logo_value = require_string(data, "logo")
    logo = (ROOT / logo_value).resolve()
    try:
        logo.relative_to(ROOT)
    except ValueError as exc:
        raise IdentityError("logo must be repository-relative") from exc
    if not logo.is_file():
        raise IdentityError(f"logo not found: {logo}")

    source_version = require_string(data, "sourceVersion")
    display_name = require_string(data, "displayName")
    internal_name = require_identifier(require_string(data, "internalName"), "internalName", r"[A-Za-z][A-Za-z0-9]*")
    brand_name = require_string(data, "brandName")
    package_name = require_string(data, "packageName")
    channel = require_identifier(require_string(data, "channel"), "channel", r"[a-z][a-z0-9-]*")
    update_url = require_string(data, "updateUrl", allow_empty=True)

    android_application_id = require_identifier(
        require_string(android, "applicationId"), "android.applicationId", r"[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)+"
    )
    android_widget_prefix = require_identifier(
        require_string(android, "widgetActionPrefix"), "android.widgetActionPrefix", r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+"
    )
    legacy_installer_app_id = require_identifier(
        require_string(windows, "legacyInstallerAppId"),
        "windows.legacyInstallerAppId",
        r"[0-9A-Fa-f]{8}(?:-[0-9A-Fa-f]{4}){3}-[0-9A-Fa-f]{12}",
    ).upper()
    legacy_internal_names = windows.get("legacyInternalNames", [])
    if not isinstance(legacy_internal_names, list) or any(not isinstance(value, str) for value in legacy_internal_names):
        raise IdentityError("windows.legacyInternalNames must be an array of strings")
    windows_legacy_internal_names = tuple(
        require_identifier(value, "windows.legacyInternalNames[]", r"[A-Za-z][A-Za-z0-9]*")
        for value in legacy_internal_names
    )
    if not windows_legacy_internal_names:
        raise IdentityError("windows.legacyInternalNames must not be empty")
    if len(set(windows_legacy_internal_names)) != len(windows_legacy_internal_names):
        raise IdentityError("windows.legacyInternalNames must not contain duplicates")
    linux_binary_name = require_identifier(
        require_string(linux, "binaryName"), "linux.binaryName", r"[a-z0-9]+(?:-[a-z0-9]+)*"
    )
    linux_package_name = require_identifier(
        require_string(linux, "packageName"), "linux.packageName", r"[a-z0-9]+(?:-[a-z0-9]+)*"
    )

    return Brand(
        source_version=source_version,
        display_name=display_name,
        internal_name=internal_name,
        brand_name=brand_name,
        package_name=package_name,
        logo=logo,
        repository=repository,
        repository_slug="/".join(repository_parts),
        channel=channel,
        update_url=update_url,
        primary_hex=primary_hex,
        primary_argb=f"0xFF{primary_hex[1:]}",
        icon_background=icon_background,
        login_scheme=require_identifier(require_string(links, "loginScheme"), "links.loginScheme", r"[a-z][a-z0-9+.-]*"),
        import_schemes=("clash", "clashmeta"),
        android_application_id=android_application_id,
        android_widget_prefix=android_widget_prefix,
        windows_legacy_installer_app_id=legacy_installer_app_id,
        windows_legacy_internal_names=windows_legacy_internal_names,
        linux_application_id=require_identifier(
            require_string(linux, "applicationId"), "linux.applicationId", r"[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)+"
        ),
        linux_binary_name=linux_binary_name,
        linux_package_name=linux_package_name,
        linux_desktop_file=require_identifier(
            require_string(linux, "desktopFileName"), "linux.desktopFileName", r"[a-z0-9-]+\.desktop"
        ),
        linux_icon_name=require_identifier(require_string(linux, "iconName"), "linux.iconName", r"[a-z0-9]+(?:-[a-z0-9]+)*"),
    )


class TextPlan:
    def __init__(self, source: Path) -> None:
        self.source = source
        self.files: dict[Path, str] = {}

    def _text(self, relative: str) -> str:
        path = self.source / relative
        if path not in self.files:
            try:
                self.files[path] = path.read_text(encoding="utf-8")
            except OSError as exc:
                raise IdentityError(f"required source file missing or unreadable: {relative}") from exc
        return self.files[path]

    def replace(self, relative: str, old: str, new: str, *, count: int = 1) -> None:
        text = self._text(relative)
        old_count = text.count(old)
        new_count = text.count(new)
        if old == new:
            if old_count != count:
                raise IdentityError(f"incompatible {relative}: expected {count} occurrences of {old!r}, found {old_count}")
            return
        marker = "\x00identity-brand\x00"
        while marker in text:
            marker += "\x00"
        protected_text = text.replace(new, marker) if new_count else text
        remaining_old_count = protected_text.count(old)
        if remaining_old_count == count:
            self.files[self.source / relative] = protected_text.replace(old, new).replace(marker, new)
            return
        if remaining_old_count == 0 and new_count >= count:
            return
        raise IdentityError(
            f"incompatible {relative}: {old!r} -> {new!r}; "
            f"expected {count} source or branded occurrences, "
            f"found source={remaining_old_count}, branded={new_count}"
        )


def build_text_plan(source: Path, brand: Brand) -> TextPlan:
    p = TextPlan(source)

    old_identity = """class AppIdentity {
  static const isDev = _useDevIdentity;

  static const productName = 'MeowX';
  static const devSuffix = 'Dev';
  static const packageId = 'com.miaomiaowux.app';

  static const compactName = isDev ? '$productName$devSuffix' : productName;
  static const displayName = isDev ? '$productName Dev' : productName;
  static const mainExecutableName = productName;
  static const coreExecutableName = '${compactName}Core';
  static const dataDirName = compactName;
  static const tunDeviceName = compactName;
}
"""
    new_identity = f"""class AppIdentity {{
  static const isDev = _useDevIdentity;

  static const productName = '{brand.display_name}';
  static const devSuffix = 'Dev';
  static const packageId = '{brand.android_application_id}';

  static const compactName = isDev ? '$productName$devSuffix' : productName;
  static const displayName = isDev ? '$productName Dev' : productName;
  static const mainExecutableName = productName;
  static const coreExecutableName = '${{compactName}}Core';
  static const dataDirName = compactName;
  static const tunDeviceName = compactName;
}}
"""
    p.replace("lib/common/identity.dart", old_identity, new_identity)

    p.replace("setup.dart", "static String get appName => 'MeowX';", f"static String get appName => '{brand.display_name}';")
    p.replace("lib/common/constant.dart", "'/tmp/MeowXSocket_", f"'/tmp/{brand.display_name}Socket_")
    p.replace("lib/common/constant.dart", "const repository = 'mmwx-group/meowC';", f"const repository = '{brand.repository_slug}';")
    p.replace("lib/common/constant.dart", "final mainIsolate = 'MeowXMainIsolate';", f"final mainIsolate = '{brand.display_name}MainIsolate';")
    p.replace("lib/common/constant.dart", "final serviceIsolate = 'MeowXServiceIsolate';", f"final serviceIsolate = '{brand.display_name}ServiceIsolate';")
    p.replace("lib/common/constant.dart", "const defaultPrimaryColor = 0xFF00897B;", f"const defaultPrimaryColor = {brand.primary_argb};")
    p.replace("lib/models/meow.dart", "@Default(0xFFB02E63) int accentColor", f"@Default({brand.primary_argb}) int accentColor")
    p.replace("lib/meowx/theme/m3.dart", "static const brandSeed = Color(0xFFB02E63);", f"static const brandSeed = Color({brand.primary_argb});")
    preset_name = "玫瑰" if brand.primary_hex == "#B02E63" else "品牌"
    p.replace("lib/meowx/theme/m3.dart", "('玫瑰', 0xFFB02E63),", f"('{preset_name}', {brand.primary_argb}),")
    p.replace("test/meowx/pages/appearance_test.dart", "'玫瑰'", f"'{preset_name}'", count=3)
    p.replace("lib/meowx/pages/me/settings_rows.dart", "https://github.com/mmwx-group/meowC", brand.repository)
    p.replace("lib/common/external_control.dart", "MeowX is not running", f"{brand.display_name} is not running")

    p.replace("lib/common/window.dart", "protocol.register('miaomiaowu');", f"protocol.register('{brand.login_scheme}');")
    p.replace("lib/common/link.dart", "uri.scheme == 'miaomiaowu'", f"uri.scheme == '{brand.login_scheme}'")
    p.replace("lib/meowx/panel/models.dart", "uri.scheme != 'miaomiaowu'", f"uri.scheme != '{brand.login_scheme}'")
    p.replace("android/app/src/main/AndroidManifest.xml", 'android:scheme="miaomiaowu"', f'android:scheme="{brand.login_scheme}"', count=8)

    p.replace("android/app/build.gradle.kts", 'applicationId = "com.miaomiaowux.app"', f'applicationId = "{brand.android_application_id}"')
    p.replace("android/app/src/main/AndroidManifest.xml", 'android:label="MeowX"', f'android:label="{brand.display_name}"', count=2)
    p.replace("android/app/src/debug/AndroidManifest.xml", 'android:label="MeowX Debug"', f'android:label="{brand.display_name} Debug"', count=2)
    for relative in (
        "android/app/src/main/res/values/strings.xml",
        "android/app/src/main/res/values-zh-rCN/strings.xml",
        "android/app/src/main/res/values-zh-rTW/strings.xml",
        "android/app/src/main/res/values-ru/strings.xml",
    ):
        p.replace(relative, ">MeowX<", f">{brand.display_name}<")
    p.replace("android/app/src/main/res/values/meowx_widget_strings.xml", ">MeowX 小号<", f">{brand.display_name} 小号<")
    p.replace("android/app/src/main/res/values/meowx_widget_strings.xml", ">MeowX 中号<", f">{brand.display_name} 中号<")
    p.replace("android/app/src/main/kotlin/com/appshub/bettbox/meowx/MeowXWidget.kt", '"com.miaomiaowux.widget.TOGGLE"', f'"{brand.android_widget_prefix}.TOGGLE"')
    p.replace("android/app/src/main/kotlin/com/appshub/bettbox/meowx/MeowXWidget.kt", '"com.miaomiaowux.widget.MODE"', f'"{brand.android_widget_prefix}.MODE"')
    p.replace("android/app/src/main/kotlin/com/appshub/bettbox/services/BaseServiceInterface.kt", 'setContentTitle("MeowX")', f'setContentTitle("{brand.display_name}")')
    p.replace("android/app/src/main/kotlin/com/appshub/bettbox/services/BaseServiceInterface.kt", '"MeowX Suspended Service"', f'"{brand.display_name} Suspended Service"')
    p.replace("android/app/src/main/kotlin/com/appshub/bettbox/services/BaseServiceInterface.kt", '"MeowX High Priority Service"', f'"{brand.display_name} High Priority Service"')
    p.replace("android/app/src/main/kotlin/com/appshub/bettbox/services/BaseServiceInterface.kt", '"MeowX Service"', f'"{brand.display_name} Service"')
    p.replace("android/app/src/main/kotlin/com/appshub/bettbox/services/BettboxVpnService.kt", 'setSession("MeowX")', f'setSession("{brand.display_name}")')

    package_windows = "windows/packaging/exe/package_windows.dart"
    p.replace(package_windows, "'MeowX-$appVersion-windows-$desc-setup'", f"'{brand.package_name}-$appVersion-windows-$desc-setup'")
    legacy_names = brand.windows_legacy_internal_names
    legacy_executable_names = [
        f"{name}.exe" for name in legacy_names
    ] + [
        f"{name}Core.exe" for name in legacy_names
    ] + [
        f"{name}HelperService.exe" for name in legacy_names
    ] + [
        f"{name}DevCore.exe" for name in legacy_names
    ] + [
        f"{name}DevHelperService.exe" for name in legacy_names
    ]
    legacy_helper_service_names = [
        f"{name}HelperService" for name in legacy_names
    ] + [
        f"{name}DevHelperService" for name in legacy_names
    ]
    legacy_task_names = [name for name in legacy_names] + [f"{name}Dev" for name in legacy_names]
    legacy_user_data_paths = [
        path
        for name in legacy_names
        for path in (name, f"kankankankankankan\\{name}")
    ]

    def dart_raw_list(values: list[str]) -> str:
        return ", ".join(f"r'{value}'" for value in values)

    legacy_identity_block = f"""  final legacyExecutableNames = <String>[{dart_raw_list(legacy_executable_names)}];
  final legacyHelperServiceNames = <String>[{dart_raw_list(legacy_helper_service_names)}];
  final legacyTaskNames = <String>[{dart_raw_list(legacy_task_names)}];
  final legacyUserDataPaths = <String>[{dart_raw_list(legacy_user_data_paths)}];
"""
    legacy_task_assignments = "\n".join(
        f"  TaskNames[{index + 1}] := '{name}';"
        for index, name in enumerate(legacy_task_names)
    )
    legacy_user_data_assignments = "\n".join(
        f"  UserDataPaths[{index + 2}] := AppDataPath + '\\{path}';"
        for index, path in enumerate(legacy_user_data_paths)
    )
    p.replace(
        package_windows,
        "  final taskName = isDev ? 'MeowX Dev' : 'MeowX';",
        "  final taskName = isDev ? 'MeowX Dev' : 'MeowX';\n"
        f"{legacy_identity_block}",
    )
    p.replace(
        package_windows,
        "    'APP_ID': makeConfig['app_id'],\n",
        f"    'APP_ID': '{brand.windows_legacy_installer_app_id}',\n",
    )
    p.replace(
        package_windows,
        "    'TASK_NAME': taskName,\n",
        "    'TASK_NAME': taskName,\n"
        "    'LEGACY_EXECUTABLE_NAMES': legacyExecutableNames,\n"
        "    'LEGACY_HELPER_SERVICE_NAMES': legacyHelperServiceNames,\n"
        "    'LEGACY_TASK_NAMES': legacyTaskNames,\n"
        "    'LEGACY_USER_DATA_PATHS': legacyUserDataPaths,\n"
        "    'LEGACY_INSTALL_DIR_NAME': r'" + legacy_names[0] + "',\n"
        f"    'LEGACY_TASK_ASSIGNMENTS': r'''{legacy_task_assignments}''',\n"
        f"    'LEGACY_USER_DATA_ASSIGNMENTS': r'''{legacy_user_data_assignments}''',\n",
    )

    inno = "windows/packaging/exe/inno_setup.iss"

    p.replace(
        inno,
        "DefaultDirName={{INSTALL_DIR_NAME}}\n",
        "DefaultDirName={{INSTALL_DIR_NAME}}\n"
        "UsePreviousAppDir=no\n",
    )
    p.replace(
        inno,
        "  Response := MsgBox(CustomMessage('RemoveUserDataPrompt'), mbConfirmation, MB_YESNOCANCEL);",
        "  if UninstallSilent then\n"
        "    Response := IDNO\n"
        "  else\n"
        "    Response := MsgBox(CustomMessage('RemoveUserDataPrompt'), mbConfirmation, MB_YESNOCANCEL);",
    )
    p.replace(
        inno,
        "CloseApplicationsFilter={{EXECUTABLE_NAME}},{{CORE_EXECUTABLE_NAME}},{{HELPER_EXECUTABLE_NAME}}",
        "CloseApplicationsFilter={{EXECUTABLE_NAME}},{{CORE_EXECUTABLE_NAME}},{{HELPER_EXECUTABLE_NAME}}"
        "{% for name in LEGACY_EXECUTABLE_NAMES %},{{name}}{% endfor %}",
    )
    p.replace(
        inno,
        "  if IsProcessRunning('{{CORE_EXECUTABLE_NAME}}') then\n"
        "    Exec('taskkill', '/f /im {{CORE_EXECUTABLE_NAME}}', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);\n"
        "end;",
        "  if IsProcessRunning('{{CORE_EXECUTABLE_NAME}}') then\n"
        "    Exec('taskkill', '/f /im {{CORE_EXECUTABLE_NAME}}', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);\n"
        "\n"
        "  {% for service in LEGACY_HELPER_SERVICE_NAMES %}\n"
        "  Exec('sc', 'stop {{service}}', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);\n"
        "  Exec('sc', 'delete {{service}}', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);\n"
        "  {% endfor %}\n"
        "\n"
        "  {% for process in LEGACY_EXECUTABLE_NAMES %}\n"
        "  if IsProcessRunning('{{process}}') then\n"
        "    Exec('taskkill', '/f /im {{process}}', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);\n"
        "  {% endfor %}\n"
        "end;",
    )
    p.replace(
        inno,
        "procedure RegisterHelperService;",
        "procedure MigrateLegacyInstall;\n"
        "var\n"
        "  UninstallKey: String;\n"
        "  LegacyDir: String;\n"
        "  NewDir: String;\n"
        "  ResultCode: Integer;\n"
        "begin\n"
        "  LegacyDir := ExpandConstant('{autopf64}\\{{LEGACY_INSTALL_DIR_NAME}}');\n"
        "  UninstallKey := 'Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{{APP_ID}}_is1';\n"
        "  if not RegQueryStringValue(HKLM, UninstallKey, 'InstallLocation', LegacyDir) then\n"
        "    RegQueryStringValue(HKCU, UninstallKey, 'InstallLocation', LegacyDir);\n"
        "  NewDir := ExpandConstant('{app}');\n"
        "  if CompareText(LegacyDir, NewDir) = 0 then\n"
        "    Exit;\n"
        "  if not DirExists(LegacyDir) then\n"
        "    Exit;\n"
        "  if DirExists(LegacyDir + '\\data') then\n"
        "  begin\n"
        "    if not DirExists(NewDir + '\\data') then\n"
        "      ForceDirectories(NewDir + '\\data');\n"
        "    Exec(ExpandConstant('{cmd}'), '/C robocopy \"' + LegacyDir + '\\data\" \"' + NewDir + '\\data\" /E /COPY:DAT /DCOPY:DAT /XC /XN /XO /R:1 /W:1', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);\n"
        "    if ResultCode > 7 then\n"
        "      Exit;\n"
        "  end;\n"
        "  DelTree(LegacyDir, True, True, True);\n"
        "end;\n\n"
        "procedure MigrateLegacyUserData;\n"
        "var\n"
        "  LegacyDataDir: String;\n"
        "  NewDataDir: String;\n"
        "begin\n"
        "  LegacyDataDir := ExpandConstant('{userappdata}\\MeowXCustom');\n"
        "  NewDataDir := ExpandConstant('{userappdata}\\com.miaomiaowux.app');\n"
        "  if DirExists(LegacyDataDir) and not DirExists(NewDataDir) then\n"
        "    RenameFile(LegacyDataDir, NewDataDir);\n"
        "end;\n\n"
        "procedure RegisterHelperService;",
    )
    p.replace(
        inno,
        "    ForceKillProcesses(False);\n  end;",
        "    ForceKillProcesses(False);\n"
        "    MigrateLegacyInstall;\n"
        "    MigrateLegacyUserData;\n"
        "  end;",
    )
    p.replace(
        inno,
        "TaskNames := ['{{TASK_NAME}}'];",
        "SetArrayLength(TaskNames, 1{% for name in LEGACY_TASK_NAMES %} + 1{% endfor %});\n"
        "  TaskNames[0] := '{{TASK_NAME}}';\n"
        "  {{LEGACY_TASK_ASSIGNMENTS}}",
    )
    p.replace(
        inno,
        "  SetArrayLength(UserDataPaths, 2);\n"
        "  UserDataPaths[0] := AppDataPath + '\\com.miaomiaowux.app';\n"
        "  UserDataPaths[1] := AppDataPath + '\\com.miaomiaowux\\MeowX';",
        "  SetArrayLength(UserDataPaths, 2{% for path in LEGACY_USER_DATA_PATHS %} + 1{% endfor %});\n"
        "  UserDataPaths[0] := AppDataPath + '\\com.miaomiaowux.app';\n"
        "  UserDataPaths[1] := AppDataPath + '\\com.miaomiaowux\\MeowX';\n"
        "  {{LEGACY_USER_DATA_ASSIGNMENTS}}",
    )

    p.replace("linux/CMakeLists.txt", 'set(BINARY_NAME "MeowX")', f'set(BINARY_NAME "{brand.linux_binary_name}")')
    p.replace("linux/CMakeLists.txt", 'set(APPLICATION_ID "com.miaomiaowux.app")', f'set(APPLICATION_ID "{brand.linux_application_id}")')
    p.replace("linux/CMakeLists.txt", "MeowXDevCore", brand.dev_core_name)
    p.replace("linux/CMakeLists.txt", "MeowXCore", brand.core_name)
    p.replace("linux/my_application.cc", '"MeowXDev.control.sock"', f'"{brand.dev_internal_name}.control.sock"')
    p.replace("linux/my_application.cc", '"MeowX.control.sock"', f'"{brand.internal_name}.control.sock"')
    p.replace("linux/my_application.cc", '"miaomiaowu:"', f'"{brand.login_scheme}:"')
    p.replace("linux/my_application.cc", '"MeowX"', f'"{brand.display_name}"', count=2)

    linux_package = "linux/packaging/package_linux.sh"
    p.replace(linux_package, '"$BUNDLE/MeowXCore"', f'"$BUNDLE/{brand.core_name}"')
    p.replace(linux_package, '"$BUNDLE/MeowX"', f'"$BUNDLE/{brand.linux_binary_name}"')
    p.replace(linux_package, 'APP_ID="com.miaomiaowux.app"', f'APP_ID="{brand.linux_application_id}"')
    p.replace(linux_package, "Name=MeowX\n", f"Name={brand.display_name}\n")
    p.replace(linux_package, "Comment=MeowX proxy client", f"Comment={brand.display_name} proxy client")
    p.replace(linux_package, "Comment[zh_CN]=MeowX 代理客户端", f"Comment[zh_CN]={brand.display_name} 代理客户端")
    p.replace(linux_package, "Icon=meowx\n", f"Icon={brand.linux_icon_name}\n")
    p.replace(linux_package, "x-scheme-handler/miaomiaowu", f"x-scheme-handler/{brand.login_scheme}")
    p.replace(
        linux_package,
        'ln -s ../share/meowx/MeowX "$PKG/usr/bin/meowx"',
        f'ln -s ../share/{brand.linux_package_name}/{brand.linux_binary_name} "$PKG/usr/bin/{brand.linux_binary_name}"',
    )
    p.replace(linux_package, "/usr/share/meowx", f"/usr/share/{brand.linux_package_name}", count=8)
    p.replace(linux_package, "/usr/bin/meowx", f"/usr/bin/{brand.linux_binary_name}", count=4)
    p.replace(linux_package, "meowx.desktop", brand.linux_desktop_file, count=2)
    p.replace(linux_package, "meowx.png", f"{brand.linux_icon_name}.png", count=2)
    p.replace(linux_package, "MeowXCore", brand.core_name, count=5)
    p.replace(
        linux_package,
        "Package: meowx",
        f"Package: {brand.linux_package_name}\n"
        "Replaces: meowx-custom\n"
        "Conflicts: meowx-custom",
    )
    p.replace(linux_package, "Maintainer: MeowX", f"Maintainer: {brand.display_name}")
    p.replace(linux_package, "Homepage: https://meowx.net", f"Homepage: {brand.repository}")
    p.replace(linux_package, "Description: MeowX proxy client", f"Description: {brand.display_name} proxy client")
    p.replace(linux_package, "Desktop client for MeowX:", f"Desktop client for {brand.display_name}:")
    p.replace(linux_package, 'DEB="$DIST/MeowX-', f'DEB="$DIST/{brand.package_name}-')
    p.replace(linux_package, 'APPDIR="$WORK/MeowX.AppDir"', f'APPDIR="$WORK/{brand.internal_name}.AppDir"')
    p.replace(linux_package, 'desktop_entry "MeowX"', f'desktop_entry "{brand.linux_binary_name}"')
    p.replace(linux_package, f'exec "$HERE/usr/share/{brand.linux_package_name}/MeowX"', f'exec "$HERE/usr/share/{brand.linux_package_name}/{brand.linux_binary_name}"')
    p.replace(linux_package, 'APPIMAGE="$DIST/MeowX-', f'APPIMAGE="$DIST/{brand.package_name}-')

    linux_smoke = "linux/packaging/smoke_linux.sh"
    p.replace(
        linux_smoke,
        "xvfb-run -a -s \"-screen 0 1440x900x24\" dbus-run-session -- bash \"$0\" \"$TAG\" --display\n",
        "if [[ ! -S /run/dbus/system_bus_socket ]]; then\n"
        "  mkdir -p /run/dbus\n"
        "  dbus-daemon --system --fork\n"
        "fi\n"
        "xvfb-run -a -s \"-screen 0 1440x900x24\" dbus-run-session -- bash \"$0\" \"$TAG\" --display\n",
    )
    p.replace(linux_smoke, "  meowx >", f"  {brand.linux_binary_name} >")
    p.replace(linux_smoke, "meowx.desktop", brand.linux_desktop_file, count=2)
    p.replace(linux_smoke, "miaomiaowu://", f"{brand.login_scheme}://", count=3)
    p.replace(linux_smoke, "x-scheme-handler/miaomiaowu", f"x-scheme-handler/{brand.login_scheme}")
    p.replace(linux_smoke, "MeowX-*", f"{brand.package_name}-*", count=2)
    p.replace(linux_smoke, "meowx-appimage.desktop", brand.linux_desktop_file, count=3)
    p.replace(linux_smoke, "/usr/share/meowx", f"/usr/share/{brand.linux_package_name}", count=4)
    p.replace(linux_smoke, "MeowXCore", brand.core_name, count=2)
    p.replace(linux_smoke, "-name MeowX", f"-name {brand.linux_binary_name}")
    # The GTK title bar and disclaimer layout put Agree at y=547 on the Xvfb screen.
    p.replace(
        linux_smoke,
        "  # 「同意」按钮：1440×900 的屏上窗口居中、对话框在正中，按钮在中心右下 (+121, +77)",
        "  # Click the center of Agree on the 1440x900 Xvfb screen.",
    )
    p.replace(linux_smoke, "xdotool mousemove 841 527 click 1", "xdotool mousemove 841 547 click 1", count=2)

    for relative in (
        "linux/packaging/appimage/make_config.yaml",
        "linux/packaging/deb/make_config.yaml",
        "linux/packaging/rpm/make_config.yaml",
    ):
        p.replace(relative, "display_name: Bettbox", f"display_name: {brand.display_name}")
        p.replace(relative, "generic_name: Bettbox", f"generic_name: {brand.display_name}")
        p.replace(relative, "startup_wm_class: com.appshub.bettbox", f"startup_wm_class: {brand.linux_application_id}")
        p.replace(relative, "  - Bettbox", f"  - {brand.brand_name}")
    p.replace("linux/packaging/deb/make_config.yaml", "package_name: Bettbox", f"package_name: {brand.linux_package_name}")
    p.replace("linux/packaging/deb/make_config.yaml", 'CORE_PATH="/usr/share/Bettbox/BettboxCore"', f'CORE_PATH="/usr/share/{brand.linux_package_name}/{brand.core_name}"', count=2)
    p.replace("linux/packaging/rpm/make_config.yaml", "/BettboxCore", f"/{brand.core_name}", count=2)

    p.replace("lib/meowx/app/linux_url_scheme.dart", "['miaomiaowu', 'clash', 'clashmeta']", f"['{brand.login_scheme}', 'clash', 'clashmeta']")
    p.replace("lib/meowx/app/linux_url_scheme.dart", "meowx-appimage.desktop", brand.linux_desktop_file, count=1)
    p.replace("lib/meowx/app/linux_url_scheme.dart", "Name=MeowX\\n", f"Name={brand.display_name}\\n")
    p.replace("lib/meowx/app/linux_url_scheme.dart", "Comment=MeowX (AppImage) link handler", f"Comment={brand.display_name} (AppImage) link handler")
    p.replace("lib/meowx/app/linux_url_scheme.dart", "Icon=meowx\\n", f"Icon={brand.linux_icon_name}\\n")
    p.replace("lib/meowx/app/linux_url_scheme.dart", "StartupWMClass=com.miaomiaowux.app", f"StartupWMClass={brand.linux_application_id}")

    settings = json.loads(CONFIG_PATH.read_text())
    def url_literal(value: str) -> str:
        if value and (urlparse(value).scheme != "https" or not urlparse(value).hostname or any(c in value for c in "'\\$\r\n")):
            raise IdentityError("Brand links and panel defaults require HTTPS")
        return "'" + value + "'"

    panel_url = settings["panel"]["defaultUrl"]
    if panel_url:
        panel_origin = urlparse(panel_url)
        if (panel_origin.path not in ("", "/") or panel_origin.params or panel_origin.query or panel_origin.fragment
                or panel_origin.username is not None or panel_origin.password is not None):
            raise IdentityError("panel.defaultUrl must be an HTTPS origin")
        card = "lib/meowx/pages/me/account_card.dart"
        p.replace(
            card,
            "  final account = ref.read(meowSettingProvider).account;\n"
            "  final host = TextEditingController(text: account.host);",
            f"  const loginOrigin = {url_literal(panel_url)};",
        )
        p.replace(card, "actions.login(host: host.text,", "actions.login(host: loginOrigin,")
        p.replace(
            card,
            "                TextField(\n"
            "                  controller: host,\n"
            "                  decoration: const InputDecoration(labelText: '主控地址', hintText: 'https://panel.example.com'),\n"
            "                  keyboardType: TextInputType.url,\n"
            "                ),\n"
            "                const SizedBox(height: 8),",
            "                // Sign-in uses the configured HTTPS origin.",
        )
    rows = "lib/meowx/pages/me/settings_rows.dart"
    if not settings["features"]["showCoreVersion"]:
        p.replace(rows, "if (meowCoreVersion.isNotEmpty) MeRow", "if (false && meowCoreVersion.isNotEmpty) MeRow")
    links = [(label, url_literal(settings["links"][key])) for key, label in (("website", "官方网站"), ("support", "客服"), ("help", "帮助文档")) if settings["links"][key]]
    if links and settings["features"]["showLinks"]:
        anchor = "        MeRow(\n          label: S.openSourceLicense,"
        entries = "".join(f"        MeRow(label: '{label}', chevron: true, onTap: () => globalState.openUrl({url})),\n" for label, url in links)
        p.replace(rows, anchor, entries + anchor)

    return p


def atomic_write(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    temporary_path = Path(temporary)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_path, path)
    finally:
        temporary_path.unlink(missing_ok=True)


def apply(source: Path, brand: Brand) -> tuple[list[str], int]:
    pubspec = source / "pubspec.yaml"
    try:
        pubspec_text = pubspec.read_text(encoding="utf-8")
    except OSError as exc:
        raise IdentityError(f"source is not a MeowX checkout: {source}") from exc
    version_match = re.search(r"^version:\s*([^+\s]+)", pubspec_text, re.MULTILINE)
    if version_match is None:
        actual = version_match.group(1) if version_match else "unknown"
        raise IdentityError(f"incompatible source version: expected {brand.source_version}, found {actual}")

    text_plan = build_text_plan(source, brand)
    payloads = {path: text.encode("utf-8") for path, text in text_plan.files.items()}
    if any((source / "core") in path.parents for path in payloads):
        raise IdentityError("internal error: proxy core modification planned")

    changed = {path: payload for path, payload in payloads.items() if not path.exists() or path.read_bytes() != payload}
    originals = {path: path.read_bytes() if path.exists() else None for path in changed}
    written: list[Path] = []
    try:
        for path in sorted(changed):
            atomic_write(path, changed[path])
            written.append(path)
    except Exception:
        for path in reversed(written):
            original = originals[path]
            if original is None:
                path.unlink(missing_ok=True)
            else:
                atomic_write(path, original)
        raise
    return [str(path.relative_to(source)) for path in sorted(changed)], len(payloads)


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[1] in {"-h", "--help"}:
        print("Usage: python scripts/identity.py <source>", file=sys.stderr if len(argv) != 2 else sys.stdout)
        return 2 if len(argv) != 2 else 0
    try:
        source = Path(argv[1]).expanduser().resolve(strict=True)
        if not source.is_dir():
            raise IdentityError(f"source is not a directory: {source}")
        brand = load_brand()
        changed, checked = apply(source, brand)
    except (IdentityError, OSError) as exc:
        print(f"identity: {exc}", file=sys.stderr)
        return 1
    print(f"Applied {brand.brand_name} identity to {source}")
    print(f"Changed {len(changed)} files; checked {checked} managed files")
    for relative in changed:
        print(relative)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
