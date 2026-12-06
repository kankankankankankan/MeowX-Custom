# [INPUT] Inno installer. [OUTPUT] Verified installation, startup and silent uninstall with user data retained.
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
$install = Start-Process $installer[0].FullName -ArgumentList @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART',"/DIR=`"$dest`"") -PassThru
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
$running.Kill(); $running.WaitForExit()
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
