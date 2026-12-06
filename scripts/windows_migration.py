#!/usr/bin/env python3
"""[INPUT]: A TextPlan-like replacement writer and validated Windows brand settings.
[OUTPUT]: Windows package variables and copy-first migration with cleanup after successful installation.
[POS]: The Windows packaging adapter owned by identity.py; it keeps legacy upgrade handling beside the installer template.
[PROTOCOL]: Update this header on change, then check AGENTS.md
"""

from __future__ import annotations

from typing import Any


def apply_windows_packaging(p: Any, brand: Any) -> None:
    package_windows = "windows/packaging/exe/package_windows.dart"
    p.replace(package_windows, "'MeowX-$appVersion-windows-$desc-setup'", f"'{brand.package_name}-$appVersion-windows-$desc-setup'")
    legacy_names = brand.windows_legacy_internal_names
    legacy_installer_app_ids = list(brand.windows_legacy_installer_app_ids)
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
    legacy_task_names = list(brand.windows_legacy_task_names)
    legacy_user_data_paths = list(brand.windows_legacy_user_data_paths)
    legacy_local_data_paths = list(brand.windows_legacy_local_data_paths)
    legacy_registry_keys = list(brand.windows_legacy_registry_keys)
    current_user_data_paths = list(brand.windows_current_user_data_paths)
    current_local_data_paths = list(brand.windows_current_local_data_paths)
    current_registry_keys = list(brand.windows_current_registry_keys)

    def dart_raw_list(values: list[str]) -> str:
        return ", ".join(f"r'{value}'" for value in values)

    legacy_identity_block = f"""  final legacyExecutableNames = <String>[{dart_raw_list(legacy_executable_names)}];
  final legacyInstallerAppIds = <String>[{dart_raw_list(legacy_installer_app_ids)}];
  final legacyHelperServiceNames = <String>[{dart_raw_list(legacy_helper_service_names)}];
  final legacyTaskNames = <String>[{dart_raw_list(legacy_task_names)}];
  final legacyUserDataPaths = <String>[{dart_raw_list(legacy_user_data_paths)}];
  final legacyLocalDataPaths = <String>[{dart_raw_list(legacy_local_data_paths)}];
  final legacyRegistryKeys = <String>[{dart_raw_list(legacy_registry_keys)}];
  final currentUserDataPaths = <String>[{dart_raw_list(current_user_data_paths)}];
  final currentLocalDataPaths = <String>[{dart_raw_list(current_local_data_paths)}];
  final currentRegistryKeys = <String>[{dart_raw_list(current_registry_keys)}];
"""
    legacy_task_assignments = "\n".join(
        f"  TaskNames[{index + 1}] := '{name}';"
        for index, name in enumerate(legacy_task_names)
    )
    legacy_only_task_assignments = "\n".join(
        f"  TaskNames[{index}] := '{name}';"
        for index, name in enumerate(legacy_task_names)
    )
    legacy_installer_app_id_assignments = "\n".join(
        f"  LegacyAppIds[{index}] := '{app_id}';"
        for index, app_id in enumerate(legacy_installer_app_ids)
    )
    legacy_executable_assignments = "\n".join(
        f"  ExecutableNames[{index}] := '{name}';"
        for index, name in enumerate(legacy_executable_names)
    )
    legacy_user_data_assignments = "\n".join(
        f"  UserDataPaths[{index + len(current_user_data_paths)}] := AppDataPath + '\\{path}';"
        for index, path in enumerate(legacy_user_data_paths)
    )
    legacy_user_data_migration_assignments = "\n".join(
        f"  LegacyDataPaths[{index}] := AppDataPath + '\\{path}';"
        for index, path in enumerate(legacy_user_data_paths)
    )
    legacy_local_data_assignments = "\n".join(
        f"  LegacyLocalDataPaths[{index}] := LocalAppDataPath + '\\{path}';"
        for index, path in enumerate(legacy_local_data_paths)
    )
    legacy_registry_assignments = "\n".join(
        f"  RegistryKeys[{index + len(current_registry_keys)}] := '{path}';"
        for index, path in enumerate(legacy_registry_keys)
    )
    legacy_only_registry_assignments = "\n".join(
        f"  RegistryKeys[{index}] := '{path}';"
        for index, path in enumerate(legacy_registry_keys)
    )
    current_user_data_migration_assignments = "\n".join(
        f"  CurrentDataPaths[{index}] := AppDataPath + '\\{path}';"
        for index, path in enumerate(current_user_data_paths)
    )
    current_local_data_migration_assignments = "\n".join(
        f"  CurrentLocalDataPaths[{index}] := LocalAppDataPath + '\\{path}';"
        for index, path in enumerate(current_local_data_paths)
    )
    current_user_data_assignments = "\n".join(
        f"  UserDataPaths[{index}] := AppDataPath + '\\{path}';"
        for index, path in enumerate(current_user_data_paths)
    )
    current_local_data_assignments = "\n".join(
        f"  LocalDataPaths[{index}] := LocalAppDataPath + '\\{path}';"
        for index, path in enumerate(current_local_data_paths)
    )
    legacy_local_data_clean_assignments = "\n".join(
        f"  LocalDataPaths[{index + len(current_local_data_paths)}] := LocalAppDataPath + '\\{path}';"
        for index, path in enumerate(legacy_local_data_paths)
    )
    current_registry_assignments = "\n".join(
        f"  RegistryKeys[{index}] := '{path}';"
        for index, path in enumerate(current_registry_keys)
    )
    p.replace(
        package_windows,
        "  final taskName = isDev ? 'MeowX Dev' : 'MeowX';",
        "  final taskName = isDev ? 'MeowX Dev' : 'MeowX';\n"
        f"{legacy_identity_block}",
    )
    p.replace(
        package_windows,
        "    'APP_NAME': makeConfig['app_name'],\n",
        f"    'APP_NAME': '{brand.internal_name}',\n",
    )
    p.replace(
        package_windows,
        "    'EXECUTABLE_NAME': makeConfig['executable_name'] ?? 'MeowX.exe',\n",
        f"    'EXECUTABLE_NAME': '{brand.internal_name}.exe',\n",
    )
    p.replace(
        package_windows,
        "    'DISPLAY_NAME': makeConfig['display_name'] ?? 'MeowX',\n",
        f"    'DISPLAY_NAME': '{brand.display_name}',\n",
    )
    p.replace(
        package_windows,
        "    'INSTALL_DIR_NAME': '{autopf64}\\\\${makeConfig['display_name'] ?? 'MeowX'}',\n",
        f"    'INSTALL_DIR_NAME': '{{autopf64}}\\\\{brand.internal_name}',\n",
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
        "    'LEGACY_INSTALLER_APP_IDS': legacyInstallerAppIds,\n"
        f"    'LEGACY_EXECUTABLE_ASSIGNMENTS': r'''{legacy_executable_assignments}''',\n"
        "    'LEGACY_HELPER_SERVICE_NAMES': legacyHelperServiceNames,\n"
        "    'LEGACY_TASK_NAMES': legacyTaskNames,\n"
        "    'LEGACY_USER_DATA_PATHS': legacyUserDataPaths,\n"
        "    'LEGACY_LOCAL_DATA_PATHS': legacyLocalDataPaths,\n"
        "    'LEGACY_REGISTRY_KEYS': legacyRegistryKeys,\n"
        "    'CURRENT_USER_DATA_PATHS': currentUserDataPaths,\n"
        "    'CURRENT_LOCAL_DATA_PATHS': currentLocalDataPaths,\n"
        "    'CURRENT_REGISTRY_KEYS': currentRegistryKeys,\n"
        "    'LEGACY_INSTALL_DIR_NAME': r'" + legacy_names[0] + "',\n"
        f"    'LEGACY_INSTALLER_APP_ID_ASSIGNMENTS': r'''{legacy_installer_app_id_assignments}''',\n"
        f"    'LEGACY_TASK_ASSIGNMENTS': r'''{legacy_task_assignments}''',\n"
        f"    'LEGACY_ONLY_TASK_ASSIGNMENTS': r'''{legacy_only_task_assignments}''',\n"
        f"    'LEGACY_USER_DATA_ASSIGNMENTS': r'''{legacy_user_data_assignments}''',\n"
        f"    'LEGACY_USER_DATA_MIGRATION_ASSIGNMENTS': r'''{legacy_user_data_migration_assignments}''',\n"
        f"    'LEGACY_LOCAL_DATA_ASSIGNMENTS': r'''{legacy_local_data_assignments}''',\n"
        f"    'LEGACY_REGISTRY_ASSIGNMENTS': r'''{legacy_registry_assignments}''',\n"
        f"    'LEGACY_ONLY_REGISTRY_ASSIGNMENTS': r'''{legacy_only_registry_assignments}''',\n"
        f"    'CURRENT_USER_DATA_MIGRATION_ASSIGNMENTS': r'''{current_user_data_migration_assignments}''',\n"
        f"    'CURRENT_LOCAL_DATA_MIGRATION_ASSIGNMENTS': r'''{current_local_data_migration_assignments}''',\n"
        f"    'CURRENT_USER_DATA_ASSIGNMENTS': r'''{current_user_data_assignments}''',\n"
        f"    'CURRENT_LOCAL_DATA_ASSIGNMENTS': r'''{current_local_data_assignments}''',\n"
        f"    'LEGACY_LOCAL_DATA_CLEAN_ASSIGNMENTS': r'''{legacy_local_data_clean_assignments}''',\n"
        f"    'CURRENT_REGISTRY_ASSIGNMENTS': r'''{current_registry_assignments}''',\n",
    )
    inno = "windows/packaging/exe/inno_setup.iss"

    p.replace(
        inno,
        "DefaultDirName={{INSTALL_DIR_NAME}}\n",
        "DefaultDirName={code:GetDefaultInstallDir}\n"
        "UsePreviousAppDir=no\n",
    )
    p.replace(
        inno,
        "  ShouldCleanUserData: Boolean;",
        "  ShouldCleanUserData: Boolean;\n"
        "  MigrationSourceDirs: TArrayOfString;\n"
        "  LegacyInstallDirs: TArrayOfString;",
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
        "function NormalizeDirectory(Directory: String): String;\n"
        "begin\n"
        "  Result := RemoveBackslashUnlessRoot(ExpandFileName(Directory));\n"
        "end;\n\n"
        "function SameDirectory(LeftDir: String; RightDir: String): Boolean;\n"
        "begin\n"
        "  Result := CompareText(NormalizeDirectory(LeftDir), NormalizeDirectory(RightDir)) = 0;\n"
        "end;\n\n"
        "function OverlappingDirectories(LeftDir: String; RightDir: String): Boolean;\n"
        "var\n"
        "  LeftPrefix: String;\n"
        "  RightPrefix: String;\n"
        "begin\n"
        "  LeftPrefix := Lowercase(AddBackslash(NormalizeDirectory(LeftDir)));\n"
        "  RightPrefix := Lowercase(AddBackslash(NormalizeDirectory(RightDir)));\n"
        "  Result := (Pos(LeftPrefix, RightPrefix) = 1) or (Pos(RightPrefix, LeftPrefix) = 1);\n"
        "end;\n\n"
        "function GetDefaultInstallDir(Param: String): String;\n"
        "var\n"
        "  UninstallKey: String;\n"
        "  PreviousDir: String;\n"
        "begin\n"
        "  Result := ExpandConstant('{{INSTALL_DIR_NAME}}');\n"
        "  UninstallKey := 'Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{{APP_ID}}_is1';\n"
        "  PreviousDir := '';\n"
        "  if not RegQueryStringValue(HKLM64, UninstallKey, 'InstallLocation', PreviousDir) then\n"
        "    if not RegQueryStringValue(HKCU64, UninstallKey, 'InstallLocation', PreviousDir) then\n"
        "      if not RegQueryStringValue(HKLM32, UninstallKey, 'InstallLocation', PreviousDir) then\n"
        "        RegQueryStringValue(HKCU32, UninstallKey, 'InstallLocation', PreviousDir);\n"
        "  if PreviousDir <> '' then\n"
        "  begin\n"
        "    PreviousDir := NormalizeDirectory(PreviousDir);\n"
        "    if CompareText(ExtractFileName(PreviousDir), '{{LEGACY_INSTALL_DIR_NAME}}') = 0 then\n"
        "      Result := AddBackslash(ExtractFileDir(PreviousDir)) + '{{APP_NAME}}'\n"
        "    else\n"
        "      Result := PreviousDir;\n"
        "  end;\n"
        "end;\n\n"
        "function CopyDirectoryContents(SourceDir: String; TargetDir: String; var ResultCode: Integer): Boolean;\n"
        "var\n"
        "  Index: Integer;\n"
        "begin\n"
        "  Result := True;\n"
        "  if not DirExists(SourceDir) then\n"
        "    Exit;\n"
        "  SourceDir := NormalizeDirectory(SourceDir);\n"
        "  TargetDir := NormalizeDirectory(TargetDir);\n"
        "  if SameDirectory(SourceDir, TargetDir) then\n"
        "    Exit;\n"
        "  if OverlappingDirectories(SourceDir, TargetDir) then\n"
        "  begin\n"
        "    Log('Refusing overlapping migration paths: ' + SourceDir + ' -> ' + TargetDir);\n"
        "    Result := False;\n"
        "    Exit;\n"
        "  end;\n"
        "  if not DirExists(TargetDir) then\n"
        "    if not ForceDirectories(TargetDir) then\n"
        "    begin\n"
        "      Result := False;\n"
        "      Exit;\n"
        "    end;\n"
        "  ResultCode := -1;\n"
        "  if not Exec(ExpandConstant('{sys}\\robocopy.exe'), '\"' + SourceDir + '\" \"' + TargetDir + '\" /E /COPY:DAT /DCOPY:DAT /XC /XN /XO /R:1 /W:1', '', SW_HIDE, ewWaitUntilTerminated, ResultCode) or\n"
        "     (ResultCode < 0) or (ResultCode > 7) then\n"
        "  begin\n"
        "    Log('Migration copy failed: ' + SourceDir + ' -> ' + TargetDir + ', code ' + IntToStr(ResultCode));\n"
        "    Result := False;\n"
        "    Exit;\n"
        "  end;\n"
        "  Index := GetArrayLength(MigrationSourceDirs);\n"
        "  SetArrayLength(MigrationSourceDirs, Index + 1);\n"
        "  MigrationSourceDirs[Index] := SourceDir;\n"
        "end;\n\n"
        "procedure AbortLegacyMigration(Message: String);\n"
        "begin\n"
        "  SuppressibleMsgBox(Message, mbError, MB_OK, IDOK);\n"
        "  Abort;\n"
        "end;\n\n"
        "function MigrateLegacyInstallDirectory(LegacyDir: String; NewDir: String): Boolean;\n"
        "var\n"
        "  ResultCode: Integer;\n"
        "  Index: Integer;\n"
        "begin\n"
        "  Result := True;\n"
        "  LegacyDir := NormalizeDirectory(LegacyDir);\n"
        "  NewDir := NormalizeDirectory(NewDir);\n"
        "  if SameDirectory(LegacyDir, NewDir) then\n"
        "    Exit;\n"
        "  if not DirExists(LegacyDir) then\n"
        "    Exit;\n"
        "  if OverlappingDirectories(LegacyDir, NewDir) then\n"
        "  begin\n"
        "    Log('Refusing overlapping installation paths: ' + LegacyDir + ' -> ' + NewDir);\n"
        "    Result := False;\n"
        "    Exit;\n"
        "  end;\n"
        "  if not CopyDirectoryContents(LegacyDir + '\\data', NewDir + '\\data', ResultCode) then\n"
        "  begin\n"
        "    Result := False;\n"
        "    Exit;\n"
        "  end;\n"
        "  Index := GetArrayLength(LegacyInstallDirs);\n"
        "  SetArrayLength(LegacyInstallDirs, Index + 1);\n"
        "  LegacyInstallDirs[Index] := LegacyDir;\n"
        "end;\n\n"
        "procedure MigrateRegisteredInstall(RootKey: Integer; UninstallKey: String; NewDir: String);\n"
        "var\n"
        "  PreviousDir: String;\n"
        "begin\n"
        "  if RegQueryStringValue(RootKey, UninstallKey, 'InstallLocation', PreviousDir) then\n"
        "    if PreviousDir <> '' then\n"
        "      if not MigrateLegacyInstallDirectory(PreviousDir, NewDir) then\n"
        "        AbortLegacyMigration('旧版安装数据复制失败，原安装目录已保留。请关闭 MeowX 后重试。');\n"
        "end;\n\n"
        "procedure MigrateLegacyInstall;\n"
        "var\n"
        "  UninstallKey: String;\n"
        "  LegacyDir: String;\n"
        "  NewDir: String;\n"
        "  LegacyAppIds: TArrayOfString;\n"
        "  i: Integer;\n"
        "begin\n"
        "  NewDir := ExpandConstant('{app}');\n"
        "  LegacyDir := ExpandConstant('{autopf64}\\{{LEGACY_INSTALL_DIR_NAME}}');\n"
        "  SetArrayLength(LegacyAppIds, 0{% for app_id in LEGACY_INSTALLER_APP_IDS %} + 1{% endfor %});\n"
        "  {{LEGACY_INSTALLER_APP_ID_ASSIGNMENTS}}\n"
        "  for i := 0 to GetArrayLength(LegacyAppIds) - 1 do\n"
        "  begin\n"
        "    UninstallKey := 'Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\' + LegacyAppIds[i] + '_is1';\n"
        "    MigrateRegisteredInstall(HKLM64, UninstallKey, NewDir);\n"
        "    MigrateRegisteredInstall(HKCU64, UninstallKey, NewDir);\n"
        "    MigrateRegisteredInstall(HKLM32, UninstallKey, NewDir);\n"
        "    MigrateRegisteredInstall(HKCU32, UninstallKey, NewDir);\n"
        "    UninstallKey := 'Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{' + LegacyAppIds[i] + '}_is1';\n"
        "    MigrateRegisteredInstall(HKLM64, UninstallKey, NewDir);\n"
        "    MigrateRegisteredInstall(HKCU64, UninstallKey, NewDir);\n"
        "    MigrateRegisteredInstall(HKLM32, UninstallKey, NewDir);\n"
        "    MigrateRegisteredInstall(HKCU32, UninstallKey, NewDir);\n"
        "  end;\n"
        "  if not MigrateLegacyInstallDirectory(LegacyDir, NewDir) then\n"
        "    AbortLegacyMigration('旧版安装数据复制失败，原安装目录已保留。请关闭 MeowX 后重试。');\n"
        "  LegacyDir := ExpandConstant('{autopf32}\\{{LEGACY_INSTALL_DIR_NAME}}');\n"
        "  if not MigrateLegacyInstallDirectory(LegacyDir, NewDir) then\n"
        "    AbortLegacyMigration('旧版 32 位安装数据复制失败，原安装目录已保留。请关闭 MeowX 后重试。');\n"
        "end;\n\n"
        "procedure MigrateLegacyUserData;\n"
        "var\n"
        "  AppDataPath: String;\n"
        "  LocalAppDataPath: String;\n"
        "  NewDataDir: String;\n"
        "  NewLocalDataDir: String;\n"
        "  CurrentDataPaths: TArrayOfString;\n"
        "  CurrentLocalDataPaths: TArrayOfString;\n"
        "  LegacyDataPaths: TArrayOfString;\n"
        "  LegacyLocalDataPaths: TArrayOfString;\n"
        "  i: Integer;\n"
        "  ResultCode: Integer;\n"
        "begin\n"
        "  AppDataPath := ExpandConstant('{userappdata}');\n"
        "  LocalAppDataPath := ExpandConstant('{localappdata}');\n"
        "  SetArrayLength(CurrentDataPaths, 0{% for path in CURRENT_USER_DATA_PATHS %} + 1{% endfor %});\n"
        "  {{CURRENT_USER_DATA_MIGRATION_ASSIGNMENTS}}\n"
        "  NewDataDir := CurrentDataPaths[0];\n"
        "  for i := 1 to GetArrayLength(CurrentDataPaths) - 1 do\n"
        "    if not CopyDirectoryContents(CurrentDataPaths[i], NewDataDir, ResultCode) then\n"
        "      AbortLegacyMigration('当前用户数据合并失败，文件仍被占用。请关闭 MeowX 后重试。');\n"
        "  SetArrayLength(LegacyDataPaths, 0{% for path in LEGACY_USER_DATA_PATHS %} + 1{% endfor %});\n"
        "  {{LEGACY_USER_DATA_MIGRATION_ASSIGNMENTS}}\n"
        "  for i := 0 to GetArrayLength(LegacyDataPaths) - 1 do\n"
        "    if not CopyDirectoryContents(LegacyDataPaths[i], NewDataDir, ResultCode) then\n"
        "      AbortLegacyMigration('旧版用户数据迁移失败，文件仍被占用。请关闭 MeowX 后重试。');\n"
        "  SetArrayLength(CurrentLocalDataPaths, 0{% for path in CURRENT_LOCAL_DATA_PATHS %} + 1{% endfor %});\n"
        "  {{CURRENT_LOCAL_DATA_MIGRATION_ASSIGNMENTS}}\n"
        "  NewLocalDataDir := CurrentLocalDataPaths[0];\n"
        "  SetArrayLength(LegacyLocalDataPaths, 0{% for path in LEGACY_LOCAL_DATA_PATHS %} + 1{% endfor %});\n"
        "  {{LEGACY_LOCAL_DATA_ASSIGNMENTS}}\n"
        "  for i := 0 to GetArrayLength(LegacyLocalDataPaths) - 1 do\n"
        "    if not CopyDirectoryContents(LegacyLocalDataPaths[i], NewLocalDataDir, ResultCode) then\n"
        "      AbortLegacyMigration('旧版本地数据迁移失败，文件仍被占用。请关闭 MeowX 后重试。');\n"
        "end;\n\n"
        "procedure CleanLegacyRegistry;\n"
        "var\n"
        "  RegistryKeys: TArrayOfString;\n"
        "  i: Integer;\n"
        "begin\n"
        "  SetArrayLength(RegistryKeys, 0{% for key in LEGACY_REGISTRY_KEYS %} + 1{% endfor %});\n"
        "  {{LEGACY_ONLY_REGISTRY_ASSIGNMENTS}}\n"
        "  for i := 0 to GetArrayLength(RegistryKeys) - 1 do\n"
        "    RegDeleteKeyIncludingSubkeys(HKCU, RegistryKeys[i]);\n"
        "end;\n\n"
        "procedure RemoveLegacyTasks;\n"
        "var\n"
        "  TaskNames: TArrayOfString;\n"
        "  i: Integer;\n"
        "  ResultCode: Integer;\n"
        "begin\n"
        "  SetArrayLength(TaskNames, 0{% for name in LEGACY_TASK_NAMES %} + 1{% endfor %});\n"
        "  {{LEGACY_ONLY_TASK_ASSIGNMENTS}}\n"
        "  for i := 0 to GetArrayLength(TaskNames) - 1 do\n"
        "    Exec('schtasks', '/Delete /TN \"' + TaskNames[i] + '\" /F', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);\n"
        "end;\n\n"
        "procedure CleanLegacyExecutables;\n"
        "var\n"
        "  ExecutableNames: TArrayOfString;\n"
        "  i: Integer;\n"
        "  ResultCode: Integer;\n"
        "begin\n"
        "  {% for service in LEGACY_HELPER_SERVICE_NAMES %}\n"
        "  Exec('sc', 'delete {{service}}', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);\n"
        "  {% endfor %}\n"
        "  SetArrayLength(ExecutableNames, 0{% for name in LEGACY_EXECUTABLE_NAMES %} + 1{% endfor %});\n"
        "  {{LEGACY_EXECUTABLE_ASSIGNMENTS}}\n"
        "  for i := 0 to GetArrayLength(ExecutableNames) - 1 do\n"
        "  begin\n"
        "    if FileExists(ExpandConstant('{app}\\' + ExecutableNames[i])) then\n"
        "      if not DeleteFile(ExpandConstant('{app}\\' + ExecutableNames[i])) then\n"
        "        Log('Retained locked legacy executable: ' + ExecutableNames[i]);\n"
        "  end;\n"
        "end;\n\n"
        "procedure CleanMigrationSources;\n"
        "var\n"
        "  i: Integer;\n"
        "begin\n"
        "  for i := 0 to GetArrayLength(MigrationSourceDirs) - 1 do\n"
        "    if DirExists(MigrationSourceDirs[i]) then\n"
        "      if not DelTree(MigrationSourceDirs[i], True, True, True) then\n"
        "        Log('Retained migration source: ' + MigrationSourceDirs[i]);\n"
        "  for i := 0 to GetArrayLength(LegacyInstallDirs) - 1 do\n"
        "    if DirExists(LegacyInstallDirs[i]) then\n"
        "      if not DelTree(LegacyInstallDirs[i], True, True, True) then\n"
        "        Log('Retained legacy installation: ' + LegacyInstallDirs[i]);\n"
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
        "    RegisterHelperService;\n  end;\nend;",
        "    RegisterHelperService;\n  end;\n"
        "\n"
        "  if CurStep = ssDone then\n"
        "  begin\n"
        "    CleanLegacyExecutables;\n"
        "    CleanMigrationSources;\n"
        "    RemoveLegacyTasks;\n"
        "    CleanLegacyRegistry;\n"
        "  end;\nend;",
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
        "    Exec('schtasks', '/Delete /TN ' + TaskNames[i] + ' /F', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);",
        "    Exec('schtasks', '/Delete /TN \"' + TaskNames[i] + '\" /F', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);",
    )
    p.replace(
        inno,
        "  UserDataPaths: TArrayOfString;\n  i: Integer;\n  AppDataPath: String;",
        "  UserDataPaths: TArrayOfString;\n  LocalDataPaths: TArrayOfString;\n  i: Integer;\n  AppDataPath: String;\n  LocalAppDataPath: String;",
    )
    p.replace(
        inno,
        "  SetArrayLength(RegistryKeys, 2);\n"
        "  RegistryKeys[0] := 'Software\\com.miaomiaowux.app';\n"
        "  RegistryKeys[1] := 'Software\\com.miaomiaowux\\MeowX';",
        "  SetArrayLength(RegistryKeys, 0{% for key in CURRENT_REGISTRY_KEYS %} + 1{% endfor %}{% for key in LEGACY_REGISTRY_KEYS %} + 1{% endfor %});\n"
        "  {{CURRENT_REGISTRY_ASSIGNMENTS}}\n"
        "  {{LEGACY_REGISTRY_ASSIGNMENTS}}",
    )
    p.replace(
        inno,
        "  SetArrayLength(UserDataPaths, 2);\n"
        "  UserDataPaths[0] := AppDataPath + '\\com.miaomiaowux.app';\n"
        "  UserDataPaths[1] := AppDataPath + '\\com.miaomiaowux\\MeowX';",
        "  SetArrayLength(UserDataPaths, 0{% for path in CURRENT_USER_DATA_PATHS %} + 1{% endfor %}{% for path in LEGACY_USER_DATA_PATHS %} + 1{% endfor %});\n"
        "  {{CURRENT_USER_DATA_ASSIGNMENTS}}\n"
        "  {{LEGACY_USER_DATA_ASSIGNMENTS}}\n"
        "  LocalAppDataPath := ExpandConstant('{localappdata}');\n"
        "  SetArrayLength(LocalDataPaths, 0{% for path in CURRENT_LOCAL_DATA_PATHS %} + 1{% endfor %}{% for path in LEGACY_LOCAL_DATA_PATHS %} + 1{% endfor %});\n"
        "  {{CURRENT_LOCAL_DATA_ASSIGNMENTS}}\n"
        "  {{LEGACY_LOCAL_DATA_CLEAN_ASSIGNMENTS}}",
    )
    p.replace(
        inno,
        "  end;\n  \n  if DirExists(AppDataPath + '\\com.miaomiaowux') then",
        "  end;\n  \n"
        "  for i := 0 to GetArrayLength(LocalDataPaths)-1 do\n"
        "  begin\n"
        "    if DirExists(LocalDataPaths[i]) then\n"
        "    begin\n"
        "      DelTree(LocalDataPaths[i], True, True, True);\n"
        "    end;\n"
        "  end;\n  \n"
        "  if DirExists(AppDataPath + '\\com.miaomiaowux') then",
    )
