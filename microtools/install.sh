#!/bin/bash
# Run without arguments for interactive setup or use --help for maintenance modes.
set -e

REPO_NAME="Python-YTRipper"
REPO_URL="https://github.com/ThatOwl/Python-YTRipper.git"
REPO_MARKER="source/yt_ripper.py"  # unique file to detect repo

install_shell_aliases_config() {
    local repo_root="$1"
    local config_dir="$repo_root/config"
    local config_file="$config_dir/shell_aliases.conf"
    local legacy_config_file="$repo_root/shell_aliases.conf"

    mkdir -p "$config_dir"

    if [ -f "$legacy_config_file" ] && [ ! -f "$config_file" ]; then
        mv "$legacy_config_file" "$config_file"
        echo "Migrated legacy alias config to: $config_file"
    fi

    if [ -f "$config_file" ]; then
        if ! grep -q '^# TAGDIR_DEFAULT_DIRECTORY=' "$config_file" && ! grep -q '^TAGDIR_DEFAULT_DIRECTORY=' "$config_file"; then
            cat >> "$config_file" <<'EOF'

# Optional default directory used by `tagDir`, `tagDirFast`, and `tagDirAll`.
# Leave commented out to let those aliases default to your current shell directory.
# TAGDIR_DEFAULT_DIRECTORY="$HOME/RipperTarget"
EOF
            echo "Updated alias config with tagger defaults: $config_file"
        else
            echo "Alias config already exists: $config_file"
        fi
        return 0
    fi

    cat > "$config_file" <<'EOF'
# Python-YTRipper shell aliases configuration
# This file is read by both microtools/shell_aliases.sh and microtools/shell_aliases.ps1.
# Override these values for your environment.

# Default file used by `ytp` (calls ytf <file>)
YTF_DEFAULT_FILE="$HOME/RipperTarget/paste-here.txt"

# Optional default directory used by `tagDir`, `tagDirFast`, and `tagDirAll`.
# Leave commented out to let those aliases default to your current shell directory.
# TAGDIR_DEFAULT_DIRECTORY="$HOME/RipperTarget"
EOF

    echo "Created alias config: $config_file"
}

# Ensure shell aliases are sourced from ~/.bashrc
install_shell_aliases() {
    local repo_root="$1"
    local aliases_file="$repo_root/microtools/shell_aliases.sh"
    local bashrc="$HOME/.bashrc"
    local source_line
    printf -v source_line 'source %q' "$aliases_file"

    if [ ! -f "$aliases_file" ]; then
        echo "Warning: alias file not found: $aliases_file"
        return 0
    fi

    touch "$bashrc"
    # Keep only one shell_aliases source line and make sure it points to this repo.
    sed -i '/source .*\/scripts\/shell_aliases\.sh/d' "$bashrc"
    sed -i '/source .*\/microtools\/shell_aliases\.sh/d' "$bashrc"
    if grep -Fqx "$source_line" "$bashrc"; then
        echo "Shell aliases already configured in $bashrc"
    else
        echo "$source_line" >> "$bashrc"
        echo "Added shell aliases to $bashrc"
    fi
}

print_post_install_help() {
    local repo_root="$1"

    echo ""
    echo "✓ Setup complete."
    echo "Repository: $repo_root"
    echo "Start the app with:"
    echo "  cd $repo_root"
    if [ -f "$repo_root/start_web_ui.sh" ]; then echo "  ./start_web_ui.sh"; fi
    echo "  ./start_w_args.sh --loop"
    echo "  ./start_autotagger_w_args.sh --loop"
    echo "  tagDir ~/Music"
    echo ""
    echo "README:"
    echo "  $repo_root/README.md"
    echo "  $repo_root/README_Autotagger.md"
    echo "Please open the README for usage, flags, loop mode, and setup details."
    echo ""
    echo "Or activate the virtual environment manually:"
    echo "  source $repo_root/.venv/bin/activate"
}

find_repo_root() {
    local bundled dir found=""
    bundled="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
    if [ -f "$bundled/$REPO_MARKER" ]; then
        echo "$bundled"
    elif [ -f "$PWD/$REPO_MARKER" ]; then
        echo "$PWD"
    else
        for dir in */; do
            [ -f "$dir$REPO_MARKER" ] || continue
            if [ -n "$found" ]; then
                echo "Multiple installations found. Run from the intended repository." >&2
                return 1
            fi
            found="$(cd "$dir" && pwd)"
        done
        echo "$found"
    fi
}

update_repository() {
    local branch remote ref
    if [ ! -e .git ] || ! branch=$(git symbolic-ref --quiet --short HEAD); then
        echo "Update requires a Git checkout on a branch." >&2
        return 1
    fi
    if ! remote=$(git config --get "branch.$branch.remote") ||
       ! ref=$(git config --get "branch.$branch.merge"); then
        echo "Branch $branch has no configured upstream." >&2
        return 1
    fi
    echo "Updating $branch from $remote ($ref). Local changes:"
    git status --short --untracked-files=no
    # Fetch exactly the upstream. Git checks the index and working tree for
    # conflicts, including ignored files, without stashing local changes.
    git fetch --no-tags -- "$remote" "$ref"
    git merge --ff-only --no-autostash --no-overwrite-ignore FETCH_HEAD
}

install_dependencies() {
    if [ ! -d .venv ]; then
        python3 -m venv .venv
    fi
    if [ ! -x .venv/bin/python ]; then
        echo "Missing .venv/bin/python. Check the existing virtual environment." >&2
        return 1
    fi
    .venv/bin/python -m pip install --require-virtualenv --no-input "$@" -r requirements.txt
}

fresh_install() {
    local root="$1" backup
    if [ -z "$root" ]; then
        git clone "$REPO_URL" "$REPO_NAME"
        cd "$REPO_NAME"
        return
    fi

    cd "$(dirname "$root")"
    backup="${root}_backup_$(date +%Y%m%d_%H%M%S)"
    if [ -e "$backup" ] || [ -L "$backup" ]; then
        echo "Backup path already exists: $backup" >&2
        return 1
    fi
    # Finish cloning before moving the old installation or any of its settings.
    git clone "$REPO_URL" "${backup}.new"
    mv "$root" "$backup"
    echo "Previous installation saved at $backup"
    mv "${backup}.new" "$root"
    cd "$root"
}

main() {
    local mode="${1:-}" root choice
    if [ "$#" -gt 1 ]; then
        echo "Specify only one mode." >&2
        return 1
    fi
    case "$mode" in
        --help|-h)
            echo "Usage: install.sh [--update | --dependencies | --repair | --repo-only]"
            echo "Without arguments, install or choose a maintenance option."
            return ;;
        ""|--update|--dependencies|--repair|--repo-only) ;;
        *) echo "Unknown option: $mode. See --help." >&2; return 1 ;;
    esac
    root=$(find_repo_root)
    if [ -z "$root" ]; then
        if [ -n "$mode" ]; then
            echo "No existing Python-YTRipper installation found." >&2
            return 1
        fi
        mode=fresh
    elif [ -z "$mode" ]; then
        echo "Existing installation: $root"
        echo "1) Update in place (Git and Python packages)"
        echo "2) Update Python packages only"
        echo "3) Repair installation (dependencies and shell aliases)"
        echo "4) Fresh install with backup (default branch, new settings)"
        echo "5) Cancel"
        read -r -p "Enter choice [1-5]: " choice
        case "$choice" in
            1) mode=--update ;;
            2) mode=--dependencies ;;
            3) mode=--repair ;;
            4) mode=fresh ;;
            5) return ;;
            *) echo "Invalid choice." >&2; return 1 ;;
        esac
    fi

    if [ "$mode" = fresh ]; then
        fresh_install "$root"
    else
        cd "$root"
    fi
    if [ "$mode" = --update ] || [ "$mode" = --repo-only ]; then
        update_repository
        if [ "$mode" = --repo-only ]; then return; fi
    fi
    if [ "$mode" = --update ] || [ "$mode" = --dependencies ]; then
        install_dependencies --upgrade
        echo "Update complete: $PWD"
    else
        install_dependencies
        install_shell_aliases_config "$PWD"
        install_shell_aliases "$PWD"
        print_post_install_help "$PWD"
    fi
}

main "$@"
