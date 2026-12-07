# Compile la Suite TICE (application unique) puis génère l'installateur.
#   .\build.ps1             -> compile Suite_TICE.exe + installateur
#   .\build.ps1 -SansSetup  -> compile seulement l'application
param([switch]$SansSetup)

$ErrorActionPreference = 'Stop'
$racine = $PSScriptRoot
$dist = Join-Path $racine 'Setup_exe\dist'
$work = Join-Path $racine 'build'

# Interpréteur : le lanceur « py » d'abord (« python » peut n'être que le raccourci du Microsoft Store)
$python = 'python'
if (Get-Command py -ErrorAction SilentlyContinue) {
    $chemin = & py -3 -c "import sys; print(sys.executable)" 2>$null
    if ($LASTEXITCODE -eq 0 -and $chemin) { $python = $chemin.Trim() }
}
Write-Host "Python : $python" -ForegroundColor Cyan

Write-Host "=== Suite_TICE.spec ===" -ForegroundColor Cyan
Push-Location $racine
try {
    & $python -m PyInstaller Suite_TICE.spec --noconfirm --clean --distpath $dist --workpath $work
    if ($LASTEXITCODE -ne 0) { throw "Échec de la compilation de Suite_TICE.spec" }
} finally {
    Pop-Location
}

if ($SansSetup) { return }

# Inno Setup (toute version : 6, 7...) — la plus récente d'abord
$iscc = @(
    (Get-Command iscc -ErrorAction SilentlyContinue).Source
    foreach ($base in @($env:ProgramFiles, ${env:ProgramFiles(x86)}, "$env:LOCALAPPDATA\Programs")) {
        if ($base) {
            Get-ChildItem $base -Directory -Filter 'Inno Setup*' -ErrorAction SilentlyContinue |
                Sort-Object Name -Descending |
                ForEach-Object { Join-Path $_.FullName 'ISCC.exe' }
        }
    }
) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1

if (-not $iscc) {
    Write-Warning "Inno Setup introuvable : ouvrez Setup_exe\script_setup.iss manuellement."
    return
}
Write-Host "Inno Setup : $iscc" -ForegroundColor Cyan
& $iscc (Join-Path $racine 'Setup_exe\script_setup.iss')
if ($LASTEXITCODE -ne 0) { throw "Échec de la génération de l'installateur" }
Write-Host "Installateur généré dans Setup_exe\Sortie_Setup" -ForegroundColor Green

