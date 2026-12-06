# [INPUT] Inno installer and generated client updater. [OUTPUT] Migration, repeated upgrade, failed-copy retention and uninstall checks.
# [POS] Windows runner.
# [PROTOCOL] Update this header on change, then check AGENTS.md
$ErrorActionPreference = 'Stop'
$installer = @(Get-ChildItem dist/*-setup.exe)
if ($installer.Count -ne 1) { throw 'Expected one installer' }
$dest = Join-Path $env:RUNNER_TEMP 'MeowXSmoke'
$legacyDir = Join-Path ${env:ProgramFiles} 'MeowXCustom'
$legacyDir32 = Join-Path ${env:ProgramFiles(x86)} 'MeowXCustom'
$legacyData = Join-Path $legacyDir 'data'
$legacyUninstallKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{CFB85AF5-3B26-57F0-928C-62171DD75D40}_is1'
$currentUninstallKey = 'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\CFB85AF5-3B26-57F0-928C-62171DD75D40_is1'
$legacyUserData = Join-Path $env:APPDATA 'MeowXCustom'
$legacyNestedUserData = Join-Path (Join-Path $env:APPDATA 'kankankankankankan') 'MeowXCustom'
$retiredUserData = Join-Path $env:APPDATA 'com.miaomiaowux.app'
$legacyLocalData = Join-Path $env:LOCALAPPDATA 'MeowXCustom'
$currentUserData = Join-Path $env:APPDATA 'com.miaomiaowux\MeowX'
$currentLocalData = Join-Path $env:LOCALAPPDATA 'MeowX'
$currentExecutableNames = @('MeowX.exe','MeowXCore.exe','MeowXHelperService.exe')
$legacyExecutablePattern = 'MeowXCustom*.exe'
$legacyRegistryKeys = @(
  'HKCU:\Software\com.kankankankankankan.meowxcustom',
  'HKCU:\Software\Kankankankankankan\MeowXCustom',
  'HKCU:\Software\com.miaomiaowux.app',
  'HKCU:\Software\com.miaomiaowux\MeowX'
)
$legacyTaskNames = @('MeowX Custom','MeowX Custom Dev','MeowXCustom','MeowXCustomDev')
$logs = Join-Path $PWD 'smoke'
New-Item -ItemType Directory -Force $logs | Out-Null

function Wait-ProcessWithTimeout($process, $name) {
  if (!$process.WaitForExit(180000)) {
    Write-Host "${name} still running after timeout. Active MeowX processes:"
    Get-Process -Name 'MeowX','MeowXCore','MeowXHelperService','MeowXDev','MeowXDevCore','MeowXDevHelperService','MeowXCustom','MeowXCustomCore','MeowXCustomHelperService' -ErrorAction SilentlyContinue |
      Select-Object Id, ProcessName, Path | Format-Table -AutoSize | Out-String | Write-Host
    Write-Host "Installed directory contents:"
    if (Test-Path $dest) { Get-ChildItem -LiteralPath $dest -Force | Select-Object Name, Length, Mode | Format-Table -AutoSize | Out-String | Write-Host }
    $process.Kill($true)
    throw "$name timed out after 180 seconds"
  }
}

function Stop-InstalledProcesses {
  Get-Service -Name 'MeowXHelperService','MeowXCustomHelperService' -ErrorAction SilentlyContinue |
    Stop-Service -NoWait
  Get-Process -Name 'MeowX','MeowXCore','MeowXHelperService','MeowXDev','MeowXDevCore','MeowXDevHelperService','MeowXCustom','MeowXCustomCore','MeowXCustomHelperService' -ErrorAction SilentlyContinue |
    Stop-Process -Force -ErrorAction SilentlyContinue
  Start-Sleep -Seconds 2
}

New-Item -ItemType Directory -Force $legacyData | Out-Null
Set-Content -LiteralPath (Join-Path $legacyData 'upgrade-marker.txt') -Value 'legacy-data' -NoNewline
New-Item -ItemType Directory -Force $dest | Out-Null
Set-Content -LiteralPath (Join-Path $dest 'MeowXCustom.exe') -Value 'legacy-executable' -NoNewline
New-Item -ItemType Directory -Force (Join-Path $legacyDir32 'data') | Out-Null
Set-Content -LiteralPath (Join-Path $legacyDir32 'data/legacy-32-marker.txt') -Value 'legacy-data-32' -NoNewline
New-Item -ItemType Directory -Force $legacyUserData | Out-Null
Set-Content -LiteralPath (Join-Path $legacyUserData 'root-marker.txt') -Value 'legacy-root-data' -NoNewline
New-Item -ItemType Directory -Force $legacyNestedUserData | Out-Null
Set-Content -LiteralPath (Join-Path $legacyNestedUserData 'nested-marker.txt') -Value 'legacy-nested-data' -NoNewline
New-Item -ItemType Directory -Force $retiredUserData | Out-Null
Set-Content -LiteralPath (Join-Path $retiredUserData 'retired-marker.txt') -Value 'retired-data' -NoNewline
New-Item -ItemType Directory -Force $legacyLocalData | Out-Null
Set-Content -LiteralPath (Join-Path $legacyLocalData 'crash-marker.dmp') -Value 'legacy-crash-data' -NoNewline
foreach ($key in $legacyRegistryKeys) {
  New-Item -Path $key -Force | Out-Null
  New-ItemProperty -Path $key -Name 'migration-marker' -Value 'legacy-registry' -PropertyType String -Force | Out-Null
}
$taskAction = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument '/c exit 0'
$taskTrigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(5)
foreach ($taskName in $legacyTaskNames) {
  Register-ScheduledTask -TaskName $taskName -Action $taskAction -Trigger $taskTrigger -Force | Out-Null
}
New-Item -Path $legacyUninstallKey -Force | Out-Null
New-ItemProperty -Path $legacyUninstallKey -Name InstallLocation -Value $legacyDir -PropertyType String -Force | Out-Null
$install = Start-Process $installer[0].FullName -ArgumentList @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART',"/DIR=`"$dest`"","/LOG=`"$logs/initial-install.log`"") -PassThru
Wait-ProcessWithTimeout $install 'Inno installation'
if ($install.ExitCode) { throw "Inno install exit $($install.ExitCode)" }
$marker = Join-Path $dest 'data/upgrade-marker.txt'
if (!(Test-Path $marker) -or (Get-Content -LiteralPath $marker -Raw) -ne 'legacy-data') { throw 'Legacy data migration failed' }
$legacy32Marker = Join-Path $dest 'data/legacy-32-marker.txt'
if (!(Test-Path $legacy32Marker) -or (Get-Content -LiteralPath $legacy32Marker -Raw) -ne 'legacy-data-32') { throw 'Legacy 32-bit data migration failed' }
if (Test-Path $legacyDir) { throw 'Legacy install directory was not removed' }
if (Test-Path $legacyDir32) { throw 'Legacy 32-bit install directory was not removed' }
foreach ($path in @($legacyUserData,$legacyNestedUserData,$retiredUserData,$legacyLocalData)) {
  if (Test-Path $path) { throw "Legacy data path was not removed: $path" }
}
if (!(Test-Path (Join-Path $currentUserData 'root-marker.txt'))) { throw 'Root user data migration failed' }
if (!(Test-Path (Join-Path $currentUserData 'nested-marker.txt'))) { throw 'Nested user data migration failed' }
if (!(Test-Path (Join-Path $currentUserData 'retired-marker.txt'))) { throw 'Retired user data migration failed' }
if (!(Test-Path (Join-Path $currentLocalData 'crash-marker.dmp'))) { throw 'Local crash data migration failed' }
foreach ($name in $currentExecutableNames) {
  if (!(Test-Path (Join-Path $dest $name))) { throw "Current Windows executable is missing: $name" }
}
if (Get-ChildItem -LiteralPath $dest -Filter $legacyExecutablePattern -File -ErrorAction SilentlyContinue) {
  throw 'Legacy MeowXCustom executable remains in the current installation directory'
}
foreach ($key in $legacyRegistryKeys) {
  if (Test-Path $key) { throw "Legacy registry key was not removed: $key" }
}
foreach ($taskName in $legacyTaskNames) {
  if (Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue) { throw "Legacy scheduled task was not removed: $taskName" }
}
Write-Host 'Windows installation and legacy data migration verified.'
$app = @(Get-ChildItem "$dest/*.exe" | Where-Object { $_.Name -notmatch 'Core|Helper|unins|crash' })
if ($app.Count -ne 1) { throw "Unexpected installed application count: $($app.Count)" }
$running = Get-Process | Where-Object { $_.Path -eq $app[0].FullName } | Select-Object -First 1
if (!$running) { $running = Start-Process $app[0].FullName -PassThru }
Start-Sleep -Seconds 10
if ($running.HasExited) { throw "Application exited early: $($running.ExitCode)" }
Write-Host 'Windows application startup verified.'

$registeredDir = (Get-ItemProperty -LiteralPath $currentUninstallKey).InstallLocation
if ($registeredDir.TrimEnd('\') -ne $dest) { throw "Unexpected registered install directory: $registeredDir" }
New-ItemProperty -LiteralPath $currentUninstallKey -Name InstallLocation -Value ($dest + '\') -PropertyType String -Force | Out-Null
$onlineWork = Join-Path $env:RUNNER_TEMP 'MeowX online 中文'
New-Item -ItemType Directory -Force $onlineWork | Out-Null
$updateScript = Join-Path $onlineWork 'update.ps1'
$env:MEOWX_SETUP_SMOKE_INPUT = Join-Path $env:RUNNER_TEMP 'meowx-setup-smoke.json'
@{
  pid = $running.Id
  installer = $installer[0].FullName
  exe = $app[0].FullName
  script = $updateScript
} | ConvertTo-Json | Set-Content -LiteralPath $env:MEOWX_SETUP_SMOKE_INPUT -Encoding utf8
flutter test test/meowx/update/windows_updater_test.dart --plain-name '导出安装版更新脚本供 Windows 安装回归执行' --reporter expanded
if ($LASTEXITCODE) { throw 'Could not generate the client setup updater script' }
Remove-Item Env:\MEOWX_SETUP_SMOKE_INPUT
$powerShell = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
$update = Start-Process $powerShell -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',"`"$updateScript`"") -PassThru
for ($attempt = 0; $attempt -lt 80 -and !(Test-Path (Join-Path $onlineWork 'started')); $attempt++) {
  Start-Sleep -Milliseconds 250
}
if (!(Test-Path (Join-Path $onlineWork 'started'))) { throw 'Client setup updater did not start' }
if (!$running.HasExited) { $running.Kill(); $running.WaitForExit() }
try {
  Wait-ProcessWithTimeout $update 'Client online update'
  if ($update.ExitCode) { throw "Client updater exit $($update.ExitCode)" }
  if (Test-Path $onlineWork) { throw 'Client updater retained its work directory after the update' }
} finally {
  Get-ChildItem -LiteralPath $onlineWork -Filter '*.log' -ErrorAction SilentlyContinue |
    Copy-Item -Destination $logs
}
Start-Sleep -Seconds 5
$restarted = Get-Process | Where-Object { $_.Path -eq $app[0].FullName } | Select-Object -First 1
if (!$restarted) { throw 'Client updater did not restart the installed application' }
if (!(Test-Path $marker)) { throw 'In-place upgrade removed migrated data' }
Write-Host 'Real client online update with trailing-slash InstallLocation verified.'

Stop-InstalledProcesses
$previousHash = (Get-FileHash -LiteralPath $app[0].FullName -Algorithm SHA256).Hash
New-Item -ItemType Directory -Force $legacyUserData | Out-Null
$lockedConfig = Join-Path $legacyUserData 'locked-config.bin'
Set-Content -LiteralPath $lockedConfig -Value 'preserve-on-failed-migration' -NoNewline
$lock = [IO.File]::Open($lockedConfig, [IO.FileMode]::Open, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None)
try {
  $failed = Start-Process $installer[0].FullName -ArgumentList @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART',"/LOG=`"$logs/failed-migration.log`"") -PassThru
  Wait-ProcessWithTimeout $failed 'Blocked migration'
  if ($failed.ExitCode -eq 0) { throw 'Locked migration unexpectedly succeeded' }
  if (!(Test-Path $app[0].FullName)) { throw 'Failed migration deleted the installed application' }
  if ((Get-FileHash -LiteralPath $app[0].FullName -Algorithm SHA256).Hash -ne $previousHash) {
    throw 'Failed migration changed the installed application'
  }
  if (!(Test-Path $lockedConfig)) { throw 'Failed migration deleted its source data' }
  if (!(Test-Path $marker)) { throw 'Failed migration deleted existing data' }
} finally {
  $lock.Dispose()
}
$retry = Start-Process $installer[0].FullName -ArgumentList @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART',"/LOG=`"$logs/retry-install.log`"") -PassThru
Wait-ProcessWithTimeout $retry 'Migration retry'
if ($retry.ExitCode) { throw "Migration retry exit $($retry.ExitCode)" }
if (!(Test-Path (Join-Path $currentUserData 'locked-config.bin'))) { throw 'Migration retry lost the configuration' }
if (Test-Path $legacyUserData) { throw 'Successful retry retained the legacy data directory' }
if (!(Test-Path $app[0].FullName)) { throw 'Repeated installation removed the application' }
Write-Host 'Failed migration preserved the application and data, and retry succeeded.'
Stop-InstalledProcesses
$userData = $currentUserData
$uninstallMarker = Join-Path $userData 'uninstall-marker.txt'
New-Item -ItemType Directory -Force $userData | Out-Null
Set-Content -LiteralPath $uninstallMarker -Value 'preserve-on-uninstall' -NoNewline
$remove = Start-Process (Get-ChildItem "$dest/unins*.exe")[0].FullName -ArgumentList '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART' -PassThru
Wait-ProcessWithTimeout $remove 'Inno uninstall'
Remove-Item -LiteralPath $legacyUninstallKey -Recurse -Force -ErrorAction SilentlyContinue
if ($remove.ExitCode) { throw "Inno uninstall exit $($remove.ExitCode)" }
if (Test-Path $app[0].FullName) { throw "Uninstall left the executable at $($app[0].FullName)" }
if (!(Test-Path -LiteralPath $uninstallMarker)) { throw 'Silent uninstall removed user data' }
Remove-Item -LiteralPath $uninstallMarker
Write-Host 'Windows silent uninstall and user data retention verified.'
