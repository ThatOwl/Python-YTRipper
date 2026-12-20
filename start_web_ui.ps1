$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
if ($env:YTRIPPER_WEB_UPDATE_REPO -eq "1") {
    & (Join-Path $PSScriptRoot "microtools\install.ps1") -RepoOnly
}

. (Join-Path $PSScriptRoot "microtools\windows_bootstrap.ps1")
$venvPython = Initialize-YtRipper -RepoRoot $PSScriptRoot -Web
& $venvPython -m web.launcher
exit $LASTEXITCODE
