# Run from a Windows x64 PowerShell session. Never installs a kernel driver.
[CmdletBinding()]
param([string]$PackagePath)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$cache = Join-Path $root 'build/client'
New-Item -ItemType Directory -Path $cache -Force | Out-Null
if (-not $PackagePath) {
    $PackagePath = Join-Path $cache 'client.nupkg'
    $url = 'https://api.nuget.org/v3-flatcontainer/nefarius.vigem.client/1.21.256/nefarius.vigem.client.1.21.256.nupkg'
    Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $PackagePath
}
if ((Get-FileHash -LiteralPath $PackagePath -Algorithm SHA256).Hash -ne 'FF460031B33E0882CD1166FE2D072D0FE97578480C61ED85DCCFA6C930FDB55E') {
    throw 'Unexpected NuGet package. Verify the source and version.'
}
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip = [IO.Compression.ZipFile]::OpenRead((Resolve-Path -LiteralPath $PackagePath).Path)
$assemblyPath = Join-Path $cache 'Nefarius.ViGEm.Client.dll'
try {
    $entry = $zip.GetEntry('lib/netstandard2.0/Nefarius.ViGEm.Client.dll')
    [IO.Compression.ZipFileExtensions]::ExtractToFile($entry,$assemblyPath,$true)
} finally { $zip.Dispose() }
$assembly = [Reflection.Assembly]::Load([IO.File]::ReadAllBytes($assemblyPath))
$resource = $assembly.GetManifestResourceStream('costura64.vigemclient.dll')
if (-not $resource) { throw 'x64 client missing' }
$out = Join-Path $cache 'ViGEmClient.dll'
$file = [IO.File]::Create($out)
try { $resource.CopyTo($file) } finally { $file.Dispose(); $resource.Dispose() }
if ((Get-FileHash -LiteralPath $out -Algorithm SHA256).Hash -ne '00303F99E1968D523FBD08A7C691D60D145B7335059EC593947841D124C10875') {
    throw 'Unexpected native DLL'
}
Copy-Item -LiteralPath $out -Destination (Join-Path $root 'src/ViGEmClient.dll') -Force
Write-Output 'Verified ViGEmClient x64.'
