# [INPUT] Inno installer. [OUTPUT] Verified installation, startup and silent uninstall with user data retained.
# [POS] Windows runner.
# [PROTOCOL] Update this header on change, then check AGENTS.md
$ErrorActionPreference = 'Stop'
$installer = @(Get-ChildItem dist/*-setup.exe)
if ($installer.Count -ne 1) { throw 'Expected one installer' }
$dest = Join-Path $env:RUNNER_TEMP 'MeowXSmoke'
$legacyDir = Join-Path ${env:ProgramFiles} 'MeowXCustom'
$legacyData = Join-Path $legacyDir 'data'
$legacyUninstallKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{CFB85AF5-3B26-57F0-928C-62171DD75D40}_is1'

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
New-Item -Path $legacyUninstallKey -Force | Out-Null
New-ItemProperty -Path $legacyUninstallKey -Name InstallLocation -Value $legacyDir -PropertyType String -Force | Out-Null
$install = Start-Process $installer[0].FullName -ArgumentList @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART',"/DIR=`"$dest`"") -PassThru
Wait-ProcessWithTimeout $install 'Inno installation'
if ($install.ExitCode) { throw "Inno install exit $($install.ExitCode)" }
$marker = Join-Path $dest 'data/upgrade-marker.txt'
if (!(Test-Path $marker) -or (Get-Content -LiteralPath $marker -Raw) -ne 'legacy-data') { throw 'Legacy data migration failed' }
if (Test-Path $legacyDir) { throw 'Legacy install directory was not removed' }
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
$userData = Join-Path $env:APPDATA 'com.miaomiaowux.app'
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
