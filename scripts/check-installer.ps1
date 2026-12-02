# [INPUT] Inno installer. [OUTPUT] Verified installation, startup and uninstall.
# [POS] Windows runner. [PROTOCOL]: Update this header on change, then check AGENTS.md
$ErrorActionPreference = 'Stop'
$installer = @(Get-ChildItem dist/*-setup.exe)
if ($installer.Count -ne 1) { throw 'Expected one installer' }
$dest = Join-Path $env:RUNNER_TEMP 'MeowXCustomSmoke'
$install = Start-Process $installer[0].FullName -ArgumentList @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART',"/DIR=`"$dest`"") -Wait -PassThru
if ($install.ExitCode) { throw "Inno install exit $($install.ExitCode)" }
$app = @(Get-ChildItem "$dest/*.exe" | Where-Object { $_.Name -notmatch 'Core|Helper|unins|crash' })
if ($app.Count -ne 1) { throw "Unexpected installed application count: $($app.Count)" }
$running = Get-Process | Where-Object { $_.Path -eq $app[0].FullName } | Select-Object -First 1
if (!$running) { $running = Start-Process $app[0].FullName -PassThru }
Start-Sleep -Seconds 10
if ($running.HasExited) { throw "Application exited early: $($running.ExitCode)" }
$running.Kill(); $running.WaitForExit()
$remove = Start-Process (Get-ChildItem "$dest/unins*.exe")[0].FullName -ArgumentList '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART' -Wait -PassThru
if ($remove.ExitCode -or (Test-Path $app[0].FullName)) { throw 'Uninstall verification failed' }
