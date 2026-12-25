param([string]$Python = 'python')
$ErrorActionPreference = 'Stop'
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    if (-not (Test-Path 'src/ViGEmClient.dll')) { & ./scripts/prepare.ps1 }
    if ((Get-FileHash src/ViGEmClient.dll -Algorithm SHA256).Hash -ne '00303F99E1968D523FBD08A7C691D60D145B7335059EC593947841D124C10875') { throw 'ViGEmClient.dll validation failed' }
    & $Python -m PyInstaller --noconfirm --onefile --windowed --icon src/j20.ico --version-file src/version.txt --add-binary 'src/ViGEmClient.dll:.' --collect-all winrt --collect-submodules bleak src/J20Hub.py
    if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
    Get-FileHash dist/J20Hub.exe -Algorithm SHA256
} finally { Pop-Location }
