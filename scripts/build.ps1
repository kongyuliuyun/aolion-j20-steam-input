param([string]$Python = 'python')
$ErrorActionPreference = 'Stop'
$previousPath = $env:PATH
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    if (-not (Test-Path 'src/ViGEmClient.dll')) { & ./scripts/prepare.ps1 }
    if ((Get-FileHash src/ViGEmClient.dll -Algorithm SHA256).Hash -ne '00303F99E1968D523FBD08A7C691D60D145B7335059EC593947841D124C10875') { throw 'ViGEmClient.dll validation failed' }
    # A venv created from Conda may not inherit its DLL search directory.
    $base = & $Python -c "import sys; print(sys.base_prefix)"
    if ($LASTEXITCODE -ne 0) { throw 'Cannot locate the Python runtime' }
    $lib = Join-Path $base 'Library\bin'
    if ((Test-Path (Join-Path $base 'conda-meta')) -and (Test-Path $lib)) {
        $env:PATH = "$lib;$previousPath"
    }
    & $Python -m PyInstaller --clean --noconfirm --onefile --windowed --icon src/j20.ico --version-file src/version.txt --add-binary 'src/ViGEmClient.dll:.' --collect-all winrt --collect-submodules bleak --name J20Hub src/launch.py
    if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
    Get-FileHash dist/J20Hub.exe -Algorithm SHA256
} finally { $env:PATH = $previousPath; Pop-Location }
