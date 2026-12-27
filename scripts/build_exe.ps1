# Build script for single-file portable Windows executable: dist/IOM-Calculator.exe
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host "[1/3] Running unit tests..." -ForegroundColor Cyan
python -m unittest discover -s tests -v
if ($LASTEXITCODE -ne 0) {
    throw "Unit tests failed! Aborting build."
}

Write-Host "[2/3] Packaging single-file IOM-Calculator.exe with PyInstaller..." -ForegroundColor Cyan
pyinstaller `
    --noconfirm `
    --clean `
    --onefile `
    --windowed `
    --name "IOM-Calculator" `
    --icon "assets/icons/items/gem.ico" `
    --add-data "data;data" `
    --add-data "assets;assets" `
    --add-data "src/modules/strategy_guide/manifest.json;src/modules/strategy_guide" `
    --add-data "src/modules/gem_calculator/manifest.json;src/modules/gem_calculator" `
    --add-data "src/modules/contract_damage/manifest.json;src/modules/contract_damage" `
    --add-data "src/modules/best_floor/manifest.json;src/modules/best_floor" `
    --add-data "src/modules/star_gain/manifest.json;src/modules/star_gain" `
    --add-data "src/modules/fishing/manifest.json;src/modules/fishing" `
    --add-data "src/modules/frogspawn/manifest.json;src/modules/frogspawn" `
    --add-data "src/modules/world3_checklist/manifest.json;src/modules/world3_checklist" `
    src/main.py

if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller build failed!"
}

$ExePath = Join-Path $Root "dist\IOM-Calculator.exe"
$SizeMB = [math]::Round((Get-Item $ExePath).Length / 1MB, 2)
Write-Host "[3/3] Build succeeded! Output: $ExePath ($SizeMB MB)" -ForegroundColor Green
