param(
    [string]$Destination = (Join-Path $PSScriptRoot "..\resources"),
    [switch]$Force
)

$ErrorActionPreference = "Stop"
$Destination = [IO.Path]::GetFullPath($Destination)
$Cache = Join-Path $Destination ".downloads"
New-Item -ItemType Directory -Force $Cache | Out-Null

$components = @(
    @{
        Name = "LanguageTool 6.6"
        Url = "https://languagetool.org/download/LanguageTool-6.6.zip"
        Archive = "LanguageTool-6.6.zip"
        Sha256 = "53600506b399bb5ffe1e4c8dec794fd378212f14aaf38ccef9b6f89314d11631"
        Target = "languagetool"
        Source = "LanguageTool-6.6"
    },
    @{
        Name = "Eclipse Temurin JRE 17.0.19+10"
        Url = "https://github.com/adoptium/temurin17-binaries/releases/download/jdk-17.0.19%2B10/OpenJDK17U-jre_x64_windows_hotspot_17.0.19_10.zip"
        Archive = "OpenJDK17U-jre_x64_windows_hotspot_17.0.19_10.zip"
        Sha256 = "79a598e1fbb4e16582d92c4ee22280a3c4d72fd52606e1e46b1223c0fe53b0da"
        Target = "java"
        Source = "jdk-17.0.19+10-jre"
    }
)

foreach ($component in $components) {
    $target = Join-Path $Destination $component.Target
    if ((Test-Path $target) -and -not $Force) {
        Write-Host "$($component.Name) already exists: $target"
        continue
    }
    $archive = Join-Path $Cache $component.Archive
    if (Test-Path $archive) {
        $cachedHash = (Get-FileHash $archive -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($cachedHash -ne $component.Sha256) {
            Write-Host "Discarding incomplete or invalid cached archive for $($component.Name)."
            Remove-Item -LiteralPath $archive -Force
        }
    }
    if (-not (Test-Path $archive)) {
        Write-Host "Downloading $($component.Name)..."
        & curl.exe -L --fail --retry 3 -o $archive $component.Url
        if ($LASTEXITCODE -ne 0) { throw "Download failed: $($component.Name)" }
    }
    $actual = (Get-FileHash $archive -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actual -ne $component.Sha256) {
        Remove-Item -LiteralPath $archive -Force
        throw "Checksum mismatch after download for $($component.Name): $actual"
    }
    $stage = Join-Path $Cache ("extract-" + $component.Target)
    if (Test-Path $stage) { Remove-Item -LiteralPath $stage -Recurse -Force }
    Expand-Archive -LiteralPath $archive -DestinationPath $stage
    $source = Join-Path $stage $component.Source
    if (-not (Test-Path $source)) { throw "Expected directory not found: $source" }
    if (Test-Path $target) { Remove-Item -LiteralPath $target -Recurse -Force }
    Move-Item -LiteralPath $source -Destination $target
    Remove-Item -LiteralPath $stage -Recurse -Force
    Write-Host "Installed $($component.Name) -> $target"
}

Write-Host "Local runtime is ready."
