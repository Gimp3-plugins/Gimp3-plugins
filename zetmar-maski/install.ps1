[CmdletBinding(SupportsShouldProcess)]
param([string]$ProfileDirectory, [switch]$CheckOnly, [ValidateRange(1, 100)][int]$KeepBackups = 3)
$ErrorActionPreference = 'Stop'
$source = Join-Path $PSScriptRoot 'plug-ins\zetmar-maski'
$required = @('zetmar-maski.py', 'zm_core.py', 'zm_gimp.py', 'zm_i18n.py', 'zm_ui.py')
foreach ($name in $required) {
    if (-not (Test-Path -LiteralPath (Join-Path $source $name) -PathType Leaf)) {
        throw "Niekompletna paczka: brak pliku $name."
    }
}
$versionLine = Select-String -LiteralPath (Join-Path $source 'zm_core.py') -Pattern "^VERSION = '([^']+)'" | Select-Object -First 1
if (-not $versionLine) { throw 'Nie znaleziono numeru wersji w zm_core.py.' }
$version = $versionLine.Matches[0].Groups[1].Value
if (-not $ProfileDirectory) {
    $gimpRoot = Join-Path $env:APPDATA 'GIMP'
    $profiles = @()
    if (Test-Path -LiteralPath $gimpRoot -PathType Container) {
        $profiles = @(Get-ChildItem -LiteralPath $gimpRoot -Directory |
            Where-Object { $_.Name -match '^3\.\d+$' } | Sort-Object { [version]$_.Name } -Descending)
    }
    if (-not $profiles.Count) { throw 'Uruchom raz GIMP 3, aby powstal profil, albo podaj -ProfileDirectory.' }
    $ProfileDirectory = $profiles[0].FullName
}
$profilePath = [IO.Path]::GetFullPath($ProfileDirectory)
$pluginsPath = Join-Path $profilePath 'plug-ins'
$destination = Join-Path $pluginsPath 'zetmar-maski'
$files = @($required | ForEach-Object { Get-Item -LiteralPath (Join-Path $source $_) })
Write-Output "Zetmar Maski $version -> $destination"
if ($CheckOnly) { Write-Output 'Pliki zrodlowe sprawdzone. Bez zmian w profilu.'; return }
if (-not $PSCmdlet.ShouldProcess($destination, 'Zainstaluj Zetmar Maski')) { return }

function Assert-InsideProfile([string]$Path) {
    $full = [IO.Path]::GetFullPath($Path)
    if (-not $full.StartsWith($profilePath.TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase)) {
        throw 'Sciezka wychodzi poza profil.'
    }
}

New-Item -ItemType Directory -Path $pluginsPath -Force | Out-Null
$stage = Join-Path $profilePath ('zetmar-maski-stage-' + [guid]::NewGuid().ToString('N'))
$backupRoot = Join-Path $profilePath 'zetmar-maski-backups'
foreach ($pathToCheck in @($destination, $stage, $backupRoot)) { Assert-InsideProfile $pathToCheck }
New-Item -ItemType Directory -Path $stage | Out-Null
$backup = $null
try {
    foreach ($file in $files) {
        $copy = Join-Path $stage $file.Name
        Copy-Item -LiteralPath $file.FullName -Destination $copy
        if ((Get-FileHash -LiteralPath $copy).Hash -ne (Get-FileHash -LiteralPath $file.FullName).Hash) {
            throw "Niepoprawna suma pliku $($file.Name)"
        }
    }
    if (Test-Path -LiteralPath $destination) {
        New-Item -ItemType Directory -Path $backupRoot -Force | Out-Null
        $backup = Join-Path $backupRoot (Get-Date -Format 'yyyyMMdd-HHmmss-ffff')
        Assert-InsideProfile $backup
        Move-Item -LiteralPath $destination -Destination $backup
    }
    Move-Item -LiteralPath $stage -Destination $destination
} catch {
    if ($backup -and (Test-Path -LiteralPath $backup) -and -not (Test-Path -LiteralPath $destination)) {
        Move-Item -LiteralPath $backup -Destination $destination
    }
    throw
} finally {
    # The staging folder is gone after a successful move; remove leftovers after a failure.
    if (Test-Path -LiteralPath $stage) { Remove-Item -LiteralPath $stage -Recurse -Force }
}
if (Test-Path -LiteralPath $backupRoot) {
    $old = @(Get-ChildItem -LiteralPath $backupRoot -Directory | Sort-Object Name -Descending | Select-Object -Skip $KeepBackups)
    foreach ($dir in $old) {
        Assert-InsideProfile $dir.FullName
        Remove-Item -LiteralPath $dir.FullName -Recurse -Force
    }
}
Write-Output 'Zainstalowano. Uruchom ponownie GIMP: Filtry > Zetmar > Maski jasnosci i koloru.'
