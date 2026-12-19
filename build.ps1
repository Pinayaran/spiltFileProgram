# build.ps1 -- build the Delivery Note Toolbox onefile .exe and stage its
# runtime files next to it.
#
# Usage:      powershell -ExecutionPolicy Bypass -File .\build.ps1
# Requires:   the app's own dependencies installed, plus:  pip install pyinstaller
#
# Output:     dist\DeliveryToolbox.exe  (one file, no _internal folder), plus a
#             few loose runtime files copied beside it in dist\.

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
Set-Location $root

# A previous onedir build leaves a dist\DeliveryToolbox\ FOLDER, which would sit
# confusingly next to the new dist\DeliveryToolbox.exe. Clear it first.
$staleDir = Join-Path $root 'dist\DeliveryToolbox'
if (Test-Path $staleDir -PathType Container) {
    Remove-Item $staleDir -Recurse -Force
    Write-Host "==> Removed stale onedir folder: $staleDir" -ForegroundColor DarkYellow
}

Write-Host '==> Building with PyInstaller (onefile)...' -ForegroundColor Cyan
pyinstaller --noconfirm 'DeliveryToolbox.spec'
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed (exit $LASTEXITCODE)" }

$exe = Join-Path $root 'dist\DeliveryToolbox.exe'
if (-not (Test-Path $exe)) { throw "Build exe not found: $exe" }
# Companion files live in the same folder as the .exe (dist\), because the GUI
# loads them from the folder that holds the .exe (GUI/config.py PROJECT_ROOT).
$distDir = Split-Path $exe -Parent

# Now-bundled scripts left loose by an earlier build would confuse (and could
# drift out of sync with the copies inside the exe). Clear them.
foreach ($stale in @('appV6.py', 'RPA-v4.py', 'rpa-attach-only.py')) {
    $p = Join-Path $distDir $stale
    if (Test-Path $p) { Remove-Item $p -Force; Write-Host "==> Removed stale loose $stale (now baked into the exe)" -ForegroundColor DarkYellow }
}

# Loaded from the folder that holds the .exe at runtime -- NOT baked into the exe.
#   mapping_config.py        : imported by appV6.py; resolves via PROJECT_ROOT on sys.path
#   notUsed_product.txt      : opened with a relative path by splitFileProgram.py
#   .env                     : config + credentials read from the project root
# (appV6.py, RPA-v4.py, rpa-attach-only.py, data-template.xlsx and irpclogo.webp
#  are baked INTO the exe -- see the .spec.)
$runtimeFiles = @(
    'mapping_config.py',
    'notUsed_product.txt',
    '.env'
)

Write-Host '==> Copying runtime files next to the .exe...' -ForegroundColor Cyan
foreach ($name in $runtimeFiles) {
    $src = Join-Path $root $name
    if (Test-Path $src) {
        Copy-Item $src -Destination $distDir -Force
        Write-Host "    + $name"
    } else {
        Write-Warning "    ! missing (skipped): $name"
    }
}

Write-Host ''
Write-Host "Done. App exe: $exe" -ForegroundColor Green
Write-Host 'Ship DeliveryToolbox.exe together with the loose files copied beside it in dist\.'
Write-Host 'The target PC needs Google Chrome installed (RPA uses browser channel "chrome").'
