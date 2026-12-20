[CmdletBinding(DefaultParameterSetName = "Interactive")]
param(
    [Parameter(ParameterSetName = "Update")][switch]$Update,
    [Parameter(ParameterSetName = "Dependencies")][switch]$Dependencies,
    [Parameter(ParameterSetName = "Repair")][switch]$Repair,
    [Parameter(ParameterSetName = "RepoOnly")][switch]$RepoOnly
)

$ErrorActionPreference = "Stop"

$repoName = "Python-YTRipper"
$repoMarker = "source\yt_ripper.py"
$repoCloneUrl = "https://github.com/ThatOwl/Python-YTRipper.git"

function Install-ShellAliasesConfig {
    param(
        [Parameter(Mandatory = $true)]
        [string]$RepoRoot
    )

    $configDir = Join-Path $RepoRoot "config"
    $configFile = Join-Path $configDir "shell_aliases.conf"
    $legacyConfigFile = Join-Path $RepoRoot "shell_aliases.conf"

    New-Item -ItemType Directory -Path $configDir -Force | Out-Null

    if ((Test-Path $legacyConfigFile -PathType Leaf) -and -not (Test-Path $configFile -PathType Leaf)) {
        Move-Item -Path $legacyConfigFile -Destination $configFile
        Write-Host "Migrated legacy alias config to: $configFile"
    }

    if (Test-Path $configFile -PathType Leaf) {
        $content = Get-Content -Path $configFile -Raw
        if ($content -notmatch '(?m)^(#\s*)?TAGDIR_DEFAULT_DIRECTORY=') {
            Add-Content -Path $configFile -Value @'

# Optional default directory used by `tagDir`, `tagDirFast`, and `tagDirAll`.
# Leave commented out to let those helpers default to your current shell directory.
# TAGDIR_DEFAULT_DIRECTORY="$HOME/RipperTarget"
'@
            Write-Host "Updated alias config with tagger defaults: $configFile"
        } else {
            Write-Host "Alias config already exists: $configFile"
        }
        return
    }

    Set-Content -Path $configFile -Value @'
# Python-YTRipper shell aliases configuration
# This file is read by both microtools/shell_aliases.sh and microtools/shell_aliases.ps1.
# Override these values for your environment.

# Default file used by `ytp` (calls ytf <file>)
YTF_DEFAULT_FILE="$HOME/RipperTarget/paste-here.txt"

# Optional default directory used by `tagDir`, `tagDirFast`, and `tagDirAll`.
# Leave commented out to let those helpers default to your current shell directory.
# TAGDIR_DEFAULT_DIRECTORY="$HOME/RipperTarget"
'@

    Write-Host "Created alias config: $configFile"
}

function Install-PowerShellAliases {
    param(
        [Parameter(Mandatory = $true)]
        [string]$RepoRoot
    )

    $aliasesFile = Join-Path $RepoRoot "microtools\shell_aliases.ps1"
    $profilePath = $PROFILE.CurrentUserCurrentHost
    if (-not $profilePath) {
        $profilePath = $PROFILE
    }

    if (-not (Test-Path $aliasesFile -PathType Leaf)) {
        Write-Warning "Alias file not found: $aliasesFile"
        return
    }

    $profileDir = Split-Path -Parent $profilePath
    if (-not (Test-Path $profileDir -PathType Container)) {
        New-Item -ItemType Directory -Path $profileDir -Force | Out-Null
    }
    if (-not (Test-Path $profilePath -PathType Leaf)) {
        New-Item -ItemType File -Path $profilePath -Force | Out-Null
    }

    $sourceLine = ". `"$aliasesFile`""
    $lines = Get-Content -Path $profilePath
    $filteredLines = foreach ($line in $lines) {
        if ($line -match 'microtools[\\/]+shell_aliases\.ps1') {
            continue
        }
        $line
    }

    if ($filteredLines.Count -ne $lines.Count) {
        Set-Content -Path $profilePath -Value $filteredLines
    }

    $profileContents = Get-Content -Path $profilePath
    if ($profileContents -contains $sourceLine) {
        Write-Host "PowerShell aliases already configured in $profilePath"
        return
    }

    Add-Content -Path $profilePath -Value $sourceLine
    Write-Host "Added PowerShell aliases to $profilePath"
}

function Print-PostInstallHelp {
    param(
        [Parameter(Mandatory = $true)]
        [string]$RepoRoot
    )

    Write-Host ""
    Write-Host "Setup complete."
    Write-Host "Repository: $RepoRoot"
    Write-Host "Start the app with:"
    Write-Host "  Set-Location `"$RepoRoot`""
    if (Test-Path -LiteralPath (Join-Path $RepoRoot "start_web_ui.cmd")) {
        Write-Host "  .\start_web_ui.cmd"
    }
    Write-Host "  .\start_w_args.ps1 --loop"
    Write-Host "  .\start_autotagger_w_args.ps1 --loop"
    Write-Host "  tagDir `"$HOME\Music`""
    Write-Host ""
    Write-Host "README:"
    Write-Host "  $RepoRoot\README.md"
    Write-Host "  $RepoRoot\README_Autotagger.md"
    Write-Host "  $RepoRoot\README_windows.md"
    Write-Host "Please open the README for usage, flags, loop mode, and setup details."
    Write-Host ""
    Write-Host "Or use the virtual environment Python directly:"
    Write-Host "  .\.venv\Scripts\python.exe .\source\yt_ripper.py --help"
}

function Find-RepoRoot {
    $bundled = Split-Path -Parent $PSScriptRoot
    foreach ($dir in @($bundled, (Get-Location).Path)) {
        if (Test-Path -LiteralPath (Join-Path $dir $repoMarker) -PathType Leaf) {
            return $dir
        }
    }

    $found = $null
    foreach ($child in Get-ChildItem -Directory) {
        if (Test-Path -LiteralPath (Join-Path $child.FullName $repoMarker) -PathType Leaf) {
            if ($found) {
                throw "Multiple installations found. Run from the intended repository."
            }
            $found = $child.FullName
        }
    }
    return $found
}

function Update-Repository {
    param([string]$RepoRoot)

    if (-not (Test-Path -LiteralPath (Join-Path $RepoRoot ".git"))) {
        throw "Update requires a Git checkout."
    }
    $branch = git -C $RepoRoot symbolic-ref --quiet --short HEAD
    if ($LASTEXITCODE -ne 0) { throw "Update requires a checked-out branch." }
    $remote = git -C $RepoRoot config --get "branch.$branch.remote"
    $ref = git -C $RepoRoot config --get "branch.$branch.merge"
    if (-not $remote -or -not $ref) { throw "Branch $branch has no configured upstream." }

    Write-Host "Updating $branch from $remote ($ref). Local changes:"
    git -C $RepoRoot status --short --untracked-files=no
    if ($LASTEXITCODE -ne 0) { throw "Could not check the working tree." }

    git -C $RepoRoot fetch --no-tags -- $remote $ref
    if ($LASTEXITCODE -ne 0) { throw "Could not fetch the configured upstream." }
    git -C $RepoRoot merge --ff-only --no-autostash --no-overwrite-ignore FETCH_HEAD
    if ($LASTEXITCODE -ne 0) { throw "Cannot fast-forward safely. Check the Git message above." }
}

function New-YtRipperVenv {
    param(
        [Parameter(Mandatory = $true)]
        [string]$RepoRoot
    )

    $venvPath = Join-Path $RepoRoot ".venv"
    if (Test-Path -LiteralPath $venvPath -PathType Container) {
        return
    }

    Write-Host "Creating virtual environment..."
    if (Get-Command py -ErrorAction SilentlyContinue) {
        & py -3 -m venv $venvPath
    } elseif (Get-Command python -ErrorAction SilentlyContinue) {
        & python -m venv $venvPath
    } else {
        throw "Could not find Python. Install Python 3 or make 'py'/'python' available on PATH."
    }

    if ($LASTEXITCODE -ne 0) {
        throw "Virtual environment creation failed."
    }
}

function Install-RepoDependencies {
    param([string]$RepoRoot, [switch]$Upgrade)

    New-YtRipperVenv -RepoRoot $RepoRoot
    $venvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
    if (-not (Test-Path -LiteralPath $venvPython -PathType Leaf)) {
        throw "Virtual environment Python not found: $venvPython"
    }

    $pipArgs = @("install", "--require-virtualenv", "--no-input")
    if ($Upgrade) { $pipArgs += "--upgrade" }
    & $venvPython -m pip @pipArgs -r (Join-Path $RepoRoot "requirements.txt")
    if ($LASTEXITCODE -ne 0) { throw "Failed to install requirements." }
}

function Install-FreshRepository {
    param([string]$RepoRoot)

    if (-not $RepoRoot) {
        $RepoRoot = Join-Path (Get-Location).Path $repoName
        git clone $repoCloneUrl $RepoRoot | Out-Host
        if ($LASTEXITCODE -ne 0) { throw "git clone failed." }
        return $RepoRoot
    }

    Set-Location -LiteralPath (Split-Path -Parent $RepoRoot)
    $backup = "${RepoRoot}_backup_$(Get-Date -Format yyyyMMdd_HHmmss)"
    if (Test-Path -LiteralPath $backup) { throw "Backup path already exists: $backup" }
    git clone $repoCloneUrl "$backup.new" | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "git clone failed." }
    Move-Item -LiteralPath $RepoRoot -Destination $backup
    Write-Host "Previous installation saved at $backup"
    Move-Item -LiteralPath "$backup.new" -Destination $RepoRoot
    return $RepoRoot
}

$repoRoot = Find-RepoRoot
$mode = $PSCmdlet.ParameterSetName
if (-not $repoRoot) {
    if ($mode -ne "Interactive") { throw "No existing Python-YTRipper installation found." }
    $mode = "Fresh"
} elseif ($mode -eq "Interactive") {
    Write-Host "Existing installation: $repoRoot"
    Write-Host "1) Update in place (Git and Python packages)"
    Write-Host "2) Update Python packages only"
    Write-Host "3) Repair installation (dependencies and shell aliases)"
    Write-Host "4) Fresh install with backup (default branch, new settings)"
    Write-Host "5) Cancel"
    switch (Read-Host "Enter choice [1-5]") {
        "1" { $mode = "Update" }
        "2" { $mode = "Dependencies" }
        "3" { $mode = "Repair" }
        "4" { $mode = "Fresh" }
        "5" { return }
        default { throw "Invalid choice." }
    }
}

if ($mode -eq "Fresh") {
    $repoRoot = Install-FreshRepository -RepoRoot $repoRoot
}
if ($mode -in "Update", "RepoOnly") {
    Update-Repository -RepoRoot $repoRoot
    if ($mode -eq "RepoOnly") { return }
}
if ($mode -in "Update", "Dependencies") {
    Install-RepoDependencies -RepoRoot $repoRoot -Upgrade
    Write-Host "Update complete: $repoRoot"
} else {
    Install-RepoDependencies -RepoRoot $repoRoot
    Install-ShellAliasesConfig -RepoRoot $repoRoot
    Install-PowerShellAliases -RepoRoot $repoRoot
    Print-PostInstallHelp -RepoRoot $repoRoot
}
