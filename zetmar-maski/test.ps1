param([string]$GimpBin = "$env:LOCALAPPDATA\Programs\GIMP 3\bin", [switch]$SkipUi)
$ErrorActionPreference = 'Stop'

function Get-GimpConsole([string]$Bin) {
    $console = Get-ChildItem -LiteralPath $Bin -Filter 'gimp-console-3*.exe' -File -ErrorAction SilentlyContinue |
        Sort-Object Name -Descending | Select-Object -First 1
    if (-not $console) { throw "Nie znaleziono gimp-console-3*.exe w $Bin. Podaj -GimpBin." }
    return $console.FullName
}

function Invoke-GimpScript([string]$Console, [string]$ProfileDir, [string]$Script) {
    $previous = $env:GIMP3_DIRECTORY
    $previousRoot = $env:ZETMAR_MASKI_TEST_ROOT
    try {
        $env:GIMP3_DIRECTORY = $ProfileDir
        $env:ZETMAR_MASKI_TEST_ROOT = $PSScriptRoot
        $file = $Script.Replace('\', '/')
        $code = "exec(compile(open(r'$file', encoding='utf-8').read(), r'$file', 'exec'))"
        & $Console --new-instance --no-interface --no-data --no-fonts --batch-interpreter=python-fu-eval -b $code --quit
        if ($LASTEXITCODE -ne 0) { throw 'GIMP zakonczyl prace bledem.' }
    } finally {
        $env:GIMP3_DIRECTORY = $previous
        $env:ZETMAR_MASKI_TEST_ROOT = $previousRoot
    }
}

function Assert-Report([string]$Path, [string]$Label) {
    if (-not (Test-Path -LiteralPath $Path)) { throw "Brak raportu: $Path" }
    $result = @(Get-Content -LiteralPath $Path -Raw | ConvertFrom-Json)
    $failed = @($result | Where-Object { -not $_.pass })
    Write-Output "${Label}: $($result.Count - $failed.Count)/$($result.Count) PASS"
    if ($failed.Count) { throw "Testy nie przeszly ($Label). Sprawdz $Path." }
}

& (Join-Path $GimpBin 'python.exe') -B -m unittest discover -s (Join-Path $PSScriptRoot 'tests') -p 'test_*.py' -v
if ($LASTEXITCODE -ne 0) { throw 'Testy jednostkowe nie przeszly.' }
$console = Get-GimpConsole $GimpBin
$work = Join-Path $PSScriptRoot 'work'
$testProfile = Join-Path $work 'test-profile-headless'
New-Item -ItemType Directory -Path $testProfile -Force | Out-Null
& (Join-Path $PSScriptRoot 'install.ps1') -ProfileDirectory $testProfile

$reports = @(@{ Script = 'integration.py'; Report = 'integration.json'; Label = 'GIMP integration' })
if (-not $SkipUi) { $reports += @{ Script = 'ui_auto.py'; Report = 'ui-auto.json'; Label = 'GTK panel' } }
foreach ($entry in $reports) {
    $report = Join-Path $work $entry.Report
    if (Test-Path -LiteralPath $report) { Remove-Item -LiteralPath $report }
    Invoke-GimpScript $console $testProfile (Join-Path $PSScriptRoot "tests\$($entry.Script)")
    Assert-Report $report $entry.Label
}
