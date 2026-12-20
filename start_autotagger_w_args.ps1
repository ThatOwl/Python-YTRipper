$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "microtools\windows_bootstrap.ps1")
$venvPython = Initialize-YtRipper -RepoRoot $PSScriptRoot
& $venvPython (Join-Path $PSScriptRoot "source\run_tagging_worker.py") @args
exit $LASTEXITCODE
