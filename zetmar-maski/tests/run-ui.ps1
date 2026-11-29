# Manual check: opens the real panel on a synthetic image and waits for you to close it.
param([string]$GimpBin = "$env:LOCALAPPDATA\Programs\GIMP 3\bin")
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$console = Get-ChildItem -LiteralPath $GimpBin -Filter 'gimp-console-3*.exe' -File |
    Sort-Object Name -Descending | Select-Object -First 1
if (-not $console) { throw "Nie znaleziono gimp-console-3*.exe w $GimpBin. Podaj -GimpBin." }
$env:GIMP3_DIRECTORY = Join-Path $root 'work\test-profile'
$env:ZETMAR_MASKI_TEST_ROOT = $root
& (Join-Path $root 'install.ps1') -ProfileDirectory $env:GIMP3_DIRECTORY
$testFile = (Join-Path $PSScriptRoot 'ui_smoke.py').Replace('\', '/')
$code = "exec(compile(open(r'$testFile', encoding='utf-8').read(), r'$testFile', 'exec'))"
& $console.FullName --new-instance --no-interface --no-data --no-fonts --batch-interpreter=python-fu-eval -b $code --quit
