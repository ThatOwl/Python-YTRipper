$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "microtools\windows_bootstrap.ps1")
$venvPython = Initialize-YtRipper -RepoRoot $PSScriptRoot
& $venvPython (Join-Path $PSScriptRoot "source\yt_ripper.py") @args
exit $LASTEXITCODE
