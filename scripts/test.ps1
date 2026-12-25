param([string]$Python = 'python')
$ErrorActionPreference = 'Stop'
$old = $env:PYTHONPATH
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    $env:PYTHONPATH = (Resolve-Path src).Path
    foreach ($t in 'tests/test.py','tests/navtest.py','tests/duotest.py','tests/settingstest.py') {
        & $Python -B $t
        if ($LASTEXITCODE -ne 0) { throw "Test failed: $t" }
    }
} finally { $env:PYTHONPATH = $old; Pop-Location }
