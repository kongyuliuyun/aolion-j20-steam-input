param([string]$Python='python', [string]$Compiler='ISCC.exe')
$ErrorActionPreference='Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    & ./scripts/build.ps1 -Python $Python
    & $Compiler /Q J20Hub.iss
    if ($LASTEXITCODE -ne 0) { throw 'Inno Setup failed' }
    Get-FileHash dist/J20Hub-Setup-*.exe -Algorithm SHA256
} finally { Pop-Location }
