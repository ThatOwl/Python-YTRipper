# Loaded after any repository update. Keep this compatible with Windows PowerShell 5.1.
function Test-YtRipperPython {
    param([string]$Python, [string[]]$PythonArgs = @(), [switch]$VirtualEnv)

    $check = 'import sys; sys.exit(sys.version_info < (3, 10))'
    if ($VirtualEnv) {
        $check = 'import sys, pip; sys.exit(sys.version_info < (3, 10) or sys.prefix == sys.base_prefix)'
    }
    try {
        & $Python @PythonArgs -I -c $check *> $null
        return $LASTEXITCODE -eq 0
    } catch {
        return $false
    }
}

function Get-YtRipperPython {
    param([string]$RepoRoot)

    # Never build Windows files over a Linux/WSL venv or clear a user's directory.
    $target = Join-Path $RepoRoot ".venv-windows"
    $python = Join-Path $target "Scripts\python.exe"
    $legacy = Join-Path $RepoRoot ".venv\Scripts\python.exe"
    foreach ($candidate in @($python, $legacy)) {
        if ((Test-Path -LiteralPath $candidate -PathType Leaf) -and
            (Test-YtRipperPython -Python $candidate -VirtualEnv)) {
            return $candidate
        }
    }

    $pythonArgs = @()
    if ((Get-Command py -CommandType Application -ErrorAction SilentlyContinue) -and
        (Test-YtRipperPython -Python py -PythonArgs @("-3"))) {
        $bootstrap = "py"
        $pythonArgs = @("-3")
    } elseif ((Get-Command python -CommandType Application -ErrorAction SilentlyContinue) -and
              (Test-YtRipperPython -Python python)) {
        $bootstrap = "python"
    } else {
        throw "Install Python 3.10 or newer for your account from python.org, enable PATH, and reopen the launcher. A Store shortcut alone cannot run Python."
    }

    try {
        Write-Host "Setting up Python in $target ..."
        & $bootstrap @pythonArgs -m venv $target | Out-Host
        if ($LASTEXITCODE -ne 0 -or -not (Test-YtRipperPython -Python $python -VirtualEnv)) {
            throw "Python could not create a working environment with pip."
        }
    } catch {
        throw "Setup failed in $target. Extract or move the project to a folder you can write to under your user folder. If .venv-windows is damaged, rename it and retry. $_"
    }
    return $python
}

function Install-RepoDependencies {
    param([string]$RepoRoot, [string]$Python, [switch]$Upgrade)

    $pipArgs = @("install", "--require-virtualenv", "--no-input", "--disable-pip-version-check", "--quiet")
    if ($Upgrade) { $pipArgs += "--upgrade" }
    & $Python -m pip @pipArgs -r (Join-Path $RepoRoot "requirements.txt")
    if ($LASTEXITCODE -ne 0) {
        throw "Could not install packages. Check your internet connection and write access to $RepoRoot, then retry."
    }
}

function Initialize-YtRipper {
    param([string]$RepoRoot, [switch]$Web)

    Set-Location -LiteralPath $RepoRoot
    $python = Get-YtRipperPython -RepoRoot $RepoRoot
    # web.launcher owns package upgrades and the YTRIPPER_WEB_UPDATE opt-out.
    if (-not $Web) {
        Install-RepoDependencies -RepoRoot $RepoRoot -Python $python | Out-Host
    }
    $env:PROJECT_ROOT = $RepoRoot
    $sourcePath = Join-Path $RepoRoot "source"
    if ($env:PYTHONPATH) { $sourcePath += ";$env:PYTHONPATH" }
    $env:PYTHONPATH = $sourcePath
    return $python
}
