$ErrorActionPreference = "Stop"
$Root = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot ".."))
$Resources = Join-Path $Root "resources"

if (-not (Test-Path (Join-Path $Resources "java\bin\java.exe"))) {
    throw "Bundled Java missing. Run scripts/bootstrap_runtime.ps1 first."
}
if (-not (Test-Path (Join-Path $Resources "languagetool\languagetool-server.jar"))) {
    throw "LanguageTool missing. Run scripts/bootstrap_runtime.ps1 first."
}

Push-Location $Root
try {
    pyside6-deploy -f --name OfflineWritingAssistant --mode standalone main.py
    $distDirs = @(Get-ChildItem -LiteralPath (Join-Path $Root "deployment") -Directory |
        Where-Object { $_.Name.EndsWith(".dist") })
    if ($distDirs.Count -ne 1) {
        throw "Expected exactly one standalone .dist directory under deployment/."
    }
    $bundledResources = Join-Path $distDirs[0].FullName "resources"
    New-Item -ItemType Directory -Force $bundledResources | Out-Null
    Copy-Item -LiteralPath (Join-Path $Resources "java") `
        -Destination (Join-Path $bundledResources "java") -Recurse -Force
    Copy-Item -LiteralPath (Join-Path $Resources "languagetool") `
        -Destination (Join-Path $bundledResources "languagetool") -Recurse -Force
    Write-Host "Build complete: $($distDirs[0].FullName)"
} finally {
    Pop-Location
}
