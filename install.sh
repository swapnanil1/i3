#!/usr/bin/env bash
# Add lightweight i3 (X11) alongside an existing Arch KDE Plasma desktop.
# Usage: ./install.sh [--dry-run] [--yes] [--doctor]
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
STATE="${XDG_STATE_HOME:-$HOME/.local/state}/i3-companion"
DEST="$DATA/i3-companion"
DRY_RUN=0 YES=0 DOCTOR=0

for arg in "$@"; do
    case "$arg" in
        --dry-run) DRY_RUN=1 ;;
        --yes) YES=1 ;;
        --doctor) DOCTOR=1 ;;
        -h|--help) sed -n '2,3s/^# //p' "$0"; exit 0 ;;
        *) echo "Unknown option: $arg" >&2; exit 2 ;;
    esac
done

say() { printf '%s\n' "$*"; }
die() { printf 'i3-companion: %s\n' "$*" >&2; exit 1; }
run() {
    if ((DRY_RUN)); then printf '[dry-run] '; printf '%q ' "$@"; printf '\n'; else "$@"; fi
}

has_amd_gpu() {
    local card
    for card in /sys/bus/pci/devices/*; do
        [[ -r $card/class && -r $card/vendor ]] || continue
        if [[ $(<"$card/class") == 0x03* && $(<"$card/vendor") == 0x1002 ]]; then
            return 0
        fi
    done
    return 1
}

packages() { awk 'NF && $1 !~ /^#/ {print $1}' "$REPO/packages/i3.txt" | sort -u; }

if ((DOCTOR)); then
    mapfile -t pkgs < <(packages)
    if has_amd_gpu; then pkgs+=(xf86-video-amdgpu); fi
    exec "$REPO/scripts/doctor" "${pkgs[@]}"
fi

((EUID != 0)) || die 'Run as your normal desktop user.'
for path in "$HOME" "$CONFIG" "$DATA" "$STATE"; do
    [[ $path == /* ]] || die 'HOME and XDG directory paths must be absolute.'
done
[[ $CONFIG == "$HOME/.config" ]] || die 'Custom XDG_CONFIG_HOME is not supported.'
[[ ${XDG_STATE_HOME:-$HOME/.local/state} == "$HOME/.local/state" ]] || die 'Custom XDG_STATE_HOME is not supported.'
[[ $HOME != *[[:space:]]* && $DATA != *[[:space:]]* ]] || die 'Paths with whitespace are not supported.'
[[ ! -e $HOME/.i3/config && ! -L $HOME/.i3/config ]] || die 'Move legacy ~/.i3/config aside first (it overrides ~/.config/i3).'

if ! ((DRY_RUN)); then
    for cmd in pacman sudo flock; do
        command -v "$cmd" >/dev/null || die "Missing: $cmd"
    done
    pacman -Q plasma-workspace >/dev/null 2>&1 ||
        die 'Start with a working Arch KDE Plasma desktop. This installer adds i3 alongside it.'
    mkdir -p "$STATE"
    exec 9>"$STATE/install.lock"
    flock -n 9 || die 'Another i3-companion installation is running.'
    if [[ -n ${XDG_RUNTIME_DIR:-} ]]; then
        exec 8>"$XDG_RUNTIME_DIR/i3-session.lock"
        flock -n 8 || die 'Log out of i3 before installing.'
    fi
    if pgrep -u "$(id -u)" -x i3 >/dev/null; then
        die 'Log out of i3 before replacing its installed files.'
    fi
fi

# Roll back user-file changes on ordinary failures; package/system edits are backed up.
stage=''
committed=0
changed=()
saved=()
stamp="$(date +%Y%m%d-%H%M%S)-$$"
BACKUP="$STATE/backups/$stamp"

rollback() {
    local status=$? i
    trap - EXIT
    if (( !DRY_RUN && !committed )); then
        for ((i=${#changed[@]}-1; i>=0; i--)); do
            rm -rf -- "${changed[i]}"
            if [[ -n ${saved[i]} ]]; then
                mv -- "${saved[i]}" "${changed[i]}" || say "RESTORE MANUALLY: ${saved[i]} -> ${changed[i]}" >&2
            fi
        done
    fi
    if (( !DRY_RUN )) && [[ -n $stage ]]; then rm -rf -- "$stage"; fi
    exit "$status"
}
trap rollback EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP

backup() {
    local path=$1 label=$2
    if [[ -e $path || -L $path ]]; then
        run mkdir -p "$BACKUP/$(dirname "$label")"
        run mv -- "$path" "$BACKUP/$label"
        changed+=("$path")
        saved+=("$BACKUP/$label")
    else
        changed+=("$path")
        saved+=('')
    fi
}

link() {
    local src=$1 dst=$2 label=$3
    if [[ -L $dst && $(readlink "$dst") == "$src" ]]; then return; fi
    backup "$dst" "$label"
    run mkdir -p "$(dirname "$dst")"
    run ln -s "$src" "$dst"
}

amd=0
has_amd_gpu && amd=1
xdir=/etc/X11/xorg.conf.d
snippets=(40-libinput.conf)
if ((amd)); then snippets+=(20-amdgpu.conf); fi

known_xorg_file() {
    local path=$1 digest
    [[ -f $path && ! -L $path ]] || return 1
    digest=$(sha256sum "$path")
    case "${path##*/}:${digest%% *}" in
        20-amdgpu.conf:575c2dea375895ddefd65ef50ac397fb5955f7f9ec01b75f2a1c6d195e745fdc|\
        20-amdgpu.conf:42eb026ef43226ca11b7b1ba7e32ec279588b26eeade21fbfba7f5f8d73f1406|\
        40-libinput.conf:0bad11963b2dd2d8f3982de996094049077144d0e0bf6517c705df82072649e2|\
        40-libinput.conf:1c0765292ec032682989dccc9e3d174ae92a0c170a9959b8be4dc3a07b2b3108) return 0 ;;
    esac
    cmp -s "$REPO/xorg/${path##*/}" "$path"
}
for name in "${snippets[@]}"; do
    dst="$xdir/$name"
    if [[ -e $dst || -L $dst ]]; then
        known_xorg_file "$dst" || die "Preserving custom $dst. Move it aside or merge manually first."
    fi
done
if ((amd)); then
    for f in /etc/X11/xorg.conf "$xdir"/*.conf; do
        [[ -f $f && $f != "$xdir/20-amdgpu.conf" ]] || continue
        [[ -r $f ]] || die "Cannot inspect $f for conflicting graphics options."
        if grep -Eiq '^[[:space:]]*Option[[:space:]]+"?(TearFree|VariableRefresh)"?[[:space:]]' "$f"; then
            die "Conflicting Xorg options in $f. Preserving this file."
        fi
    done
fi

say 'i3-companion: optional X11 session alongside KDE Plasma. No display manager will be replaced.'
mapfile -t pkgs < <(packages)
if ((amd)); then pkgs+=(xf86-video-amdgpu); fi
pargs=(-Syu --needed)
((YES)) && pargs+=(--noconfirm)
run sudo pacman "${pargs[@]}" "${pkgs[@]}"

# Build Eww v0.6.0 (X11) as the desktop user if not already installed.
if ! "$REPO/scripts/desk" --check; then
    tools=(gcc pkgconf git)
    if ! cargo --version >/dev/null 2>&1; then tools+=(rust); fi
    missing=()
    for pkg in "${tools[@]}"; do
        pacman -Qq "$pkg" >/dev/null 2>&1 || missing+=("$pkg")
    done
    if (( ${#missing[@]} )); then
        margs=(-S --needed --asdeps)
        ((YES)) && margs+=(--noconfirm)
        run sudo pacman "${margs[@]}" "${missing[@]}"
    fi
    (
        src='<temporary-directory>'
        if ! ((DRY_RUN)); then
            src=$(mktemp -d)
            trap 'rm -rf -- "$src"' EXIT
        fi
        run git clone --depth 1 --branch v0.6.0 https://github.com/elkowar/eww "$src"
        run git -C "$src" checkout --detach d87c2fdbfdc012e76d229e4e9ea3325bc0f23e89
        # Rust 1.80+ cannot infer a boxed slice type in time 0.3.34.
        run cargo update --manifest-path "$src/Cargo.toml" -p time@0.3.34 --precise 0.3.36
        run cargo build --manifest-path "$src/Cargo.toml" --target-dir "$src/target" \
            --release --locked -p eww --no-default-features --features x11
        run install -Dm755 "$src/target/release/eww" "$HOME/.local/lib/i3-companion/bin/eww"
    )
    if (( ${#missing[@]} )); then
        rargs=(-Ru)
        ((YES)) && rargs+=(--noconfirm)
        run sudo pacman "${rargs[@]}" "${missing[@]}" ||
            say 'Could not remove unused Eww build tools. Continuing setup.' >&2
    fi
fi

# Configure unlimited retries for i3lock only (Plasma's kscreenlocker is untouched).
if ((DRY_RUN)); then
    "$REPO/scripts/lock-policy" --dry-run
else
    "$REPO/scripts/lock-policy" --install
fi

# Stage managed copy and render initial theme before replacing user files.
if ((DRY_RUN)); then
    stage="$DATA/.i3-companion-stage-dry-run"
else
    mkdir -p "$DATA"
    stage=$(mktemp -d "$DATA/.i3-companion-stage.XXXXXX")
fi
for dir in config productivity scripts session themes xorg; do
    run cp -a "$REPO/$dir" "$stage/$dir"
done
if ! ((DRY_RUN)); then
    chmod +x "$stage/scripts/"* "$stage/session/i3-desktop"
    "$stage/scripts/theme" --prepare
fi

backup "$DEST" installed-files
run mv -- "$stage" "$DEST"
stage=''

link "$DEST" "$CONFIG/i3-companion" config/i3-companion
link "$DEST/config/i3" "$CONFIG/i3" config/i3
link "$DEST/session/portals.conf" "$CONFIG/xdg-desktop-portal/i3-portals.conf" portals/i3-portals.conf

# Seed Brave flags only on a fresh profile so Plasma and i3 share KWallet6.
brave_flags="$CONFIG/brave-flags.conf"
if [[ ! -e $brave_flags && ! -L $brave_flags ]]; then
    if [[ ! -e $CONFIG/BraveSoftware/Brave-Browser ]]; then
        if ((DRY_RUN)); then
            say "[dry-run] write $brave_flags (--password-store=kwallet6, --ozone-platform-hint=auto)"
        else
            cat >"$brave_flags" <<'FLAGS'
--password-store=kwallet6
--ozone-platform-hint=auto
FLAGS
            changed+=("$brave_flags")
            saved+=('')
        fi
    else
        say "Note: existing Brave profile found without $brave_flags. Verify --password-store before switching desktops."
    fi
fi

# Install session entry and Xorg snippets with adjacent timestamped backups.
for spec in 'session/i3-desktop /usr/local/bin/i3-desktop 755' \
            'session/i3-desktop.desktop /usr/share/xsessions/i3-desktop.desktop 644'; do
    read -r source target mode <<<"$spec"
    if [[ -e $target ]] && ! cmp -s "$REPO/$source" "$target"; then
        run sudo cp -a "$target" "$target.bak-$stamp"
    fi
    run sudo install -Dm"$mode" "$REPO/$source" "$target"
done

for name in "${snippets[@]}"; do
    dst="$xdir/$name"
    if [[ -f $dst ]] && cmp -s "$REPO/xorg/$name" "$dst"; then continue; fi
    if [[ -e $dst ]]; then run sudo cp -a "$dst" "$dst.bak-$stamp"; fi
    run sudo install -Dm644 "$REPO/xorg/$name" "$dst"
done

committed=1
say "Installed copy: $DEST"
say "Backups (if needed): $BACKUP"
say 'Log out of Plasma fully, then choose "i3 (KDE companion)" in plasma-login-manager.'
say 'Plasma Wayland remains your primary desktop and its settings were not modified.'
