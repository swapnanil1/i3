#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$(realpath "$0")")"
repo=$PWD
config=$HOME/.config
if [[ $repo == "$config/i3/"* || $repo == "$config/i3-next/"* ]]; then
    echo "Clone outside the configuration directories, for example in ~/i3-next." >&2
    exit 1
fi
etc=/etc
dry=false
yes=false
doctor=false
gaming=false
for arg; do
    case $arg in
        --dry-run) dry=true ;;
        --yes) yes=true ;;
        --doctor) doctor=true ;;
        --gaming) gaming=true ;;
        *) echo 'Usage: ./install.sh [--dry-run] [--yes] [--doctor] [--gaming]' >&2; exit 2 ;;
    esac
done
die() { echo "i3-next: $*" >&2; exit 1; }
run() {
    if $dry; then printf '  %q' "$@"; printf '\n'; else "$@"; fi
}
# Look for kernel controllers, rfkill entries (including blocked radios),
# or a standard Bluetooth USB interface before the driver binds.
has_bluetooth() {
    local sys=$1 path
    for path in "$sys"/class/bluetooth/hci*; do
        [[ -d $path ]] && return 0
    done
    for path in "$sys"/class/rfkill/*/type; do
        [[ -r $path && $(<"$path") == bluetooth ]] && return 0
    done
    for path in "$sys"/bus/usb/devices/*/bInterfaceClass; do
        [[ -r $path && $(<"$path") == e0 ]] || continue
        [[ $(<"${path%/*}/bInterfaceSubClass") == 01 && $(<"${path%/*}/bInterfaceProtocol") == 01 ]] && return 0
    done
    return 1
}
# A fresh installation may lack lspci.
hardware() {
    local sys=$1 cpu=$2 card
    amd=false
    for card in "$sys"/bus/pci/devices/*; do
        [[ -r $card/class && -r $card/vendor ]] || continue
        if [[ $(<"$card/class") == 0x03* && $(<"$card/vendor") == 0x1002 ]]; then amd=true; fi
    done
    mapfile -t packages < <(grep -hvE '^[[:space:]]*(#|$)' packages/*.txt)
    # CachyOS ships Brave. Plain Arch may only have a locally installed copy.
    if pacman -Si brave-bin >/dev/null 2>&1; then
        packages+=(brave-bin)
    fi
    bluetooth=false
    if has_bluetooth "$sys"; then
        bluetooth=true
        packages+=(bluez bluez-utils blueman)
    fi
    if pacman -Qq networkmanager >/dev/null 2>&1; then
        packages+=(network-manager-applet nm-connection-editor)
    fi
    if $amd; then packages+=(xf86-video-amdgpu vulkan-radeon linux-firmware-amdgpu); fi
    if grep -q AuthenticAMD "$cpu"; then packages+=(amd-ucode)
    elif grep -q GenuineIntel "$cpu"; then packages+=(intel-ucode); fi
}
hardware /sys /proc/cpuinfo
game_libs=(lib32-mesa lib32-vulkan-radeon lib32-libpulse lib32-libxrandr lib32-libxcursor lib32-libxi)
if $gaming; then
    $amd || die '--gaming targets AMD Radeon graphics. No AMD display controller detected.'
    packages+=(steam "${game_libs[@]}" vulkan-tools)
elif $doctor && $amd && pacman -Qq steam >/dev/null 2>&1; then
    packages+=("${game_libs[@]}")
fi
if $doctor; then
    exec scripts/doctor "${packages[@]}"
fi
(( EUID != 0 )) || die 'Run as the desktop user with sudo privileges.'
[[ -e $etc/arch-release ]] || die 'This installer targets Arch Linux.'
[[ ${XDG_CONFIG_HOME:-$config} == "$config" ]] || die 'The stock profile expects ~/.config.'
command -v pacman >/dev/null && command -v sudo >/dev/null || die 'Install pacman and sudo first.'
[[ ! -e $HOME/.i3/config && ! -L $HOME/.i3/config ]] || die 'Move your legacy ~/.i3/config aside first. It takes precedence over ~/.config/i3.'
if ! $dry; then
    systemctl list-unit-files --no-pager >/dev/null || die 'Boot into the installed system with systemd first.'
fi
ly_unit=$(systemctl list-unit-files 'ly@tty*.service' --state=enabled --no-legend --no-pager 2>/dev/null | awk 'NR==1 {print $1}' || :)
if [[ -L $etc/systemd/system/display-manager.service ]]; then
    dm=$(basename "$(readlink "$etc/systemd/system/display-manager.service")")
    case $dm in
        ly@tty*.service|ly.service) ly_unit=$dm ;;
        *) die "$dm is configured. Disable it before switching to Ly." ;;
    esac
elif systemctl is-enabled --quiet display-manager.service 2>/dev/null; then
    die 'An existing login manager is enabled. Resolve it before enabling Ly.'
elif systemctl is-enabled --quiet ly.service 2>/dev/null; then
    ly_unit=ly.service
fi
fresh_ly=false
if ! pacman -Qq ly >/dev/null 2>&1 && [[ ! -e $etc/ly/config.ini ]]; then fresh_ly=true; fi

# Only migrate byte-identical files from the original project.
stamp=$(date +%Y%m%d-%H%M%S)-$$
xdir=$etc/X11/xorg.conf.d
hook=$etc/X11/xinit/xinitrc.d/90-i3-next.sh
if [[ -L $hook || ( -e $hook && ! -f $hook ) ]] ||
    { [[ -e $hook ]] && ! cmp -s xorg/90-i3-next.sh "$hook"; }; then
    die "Preserving custom $hook. Move it aside or merge manually first."
fi
known_file() {
    local path=$1 digest
    [[ -f $path && ! -L $path ]] || return 1
    digest=$(sha256sum "$path")
    case "${path##*/}:${digest%% *}" in
        20-amdgpu.conf:575c2dea375895ddefd65ef50ac397fb5955f7f9ec01b75f2a1c6d195e745fdc|\
        40-libinput.conf:0bad11963b2dd2d8f3982de996094049077144d0e0bf6517c705df82072649e2) return 0 ;;
    esac
    cmp -s "xorg/${path##*/}" "$path"
}
snippets=(40-libinput.conf)
if $amd; then snippets+=(20-amdgpu.conf); fi
for name in "${snippets[@]}"; do
    dst=$xdir/$name
    if [[ -e $dst || -L $dst ]]; then
        known_file "$dst" || die "Preserving custom $dst. Move it aside or merge manually first."
    fi
done
if $amd; then
    for f in "$etc/X11/xorg.conf" "$xdir"/*.conf; do
        [[ -f $f && $f != "$xdir/20-amdgpu.conf" ]] || continue
        [[ -r $f ]] || die "Cannot check $f for conflicting graphics settings."
        if grep -Eiq '^[[:space:]]*Option[[:space:]]+"?(TearFree|VariableRefresh)"?[[:space:]]' "$f"; then
            die "Conflicting Xorg options in $f. Preserving this file."
        fi
    done
fi
if $gaming; then
    conf=$etc/pacman.conf
    repos=$(pacman-conf --config "$conf" --repo-list) || die "Cannot read $conf."
    if ! grep -qx multilib <<< "$repos"; then
        mirrors=$etc/pacman.d/mirrorlist
        [[ -s $conf && ! -L $conf && -r $mirrors ]] ||
            die 'Enable multilib manually for this custom pacman configuration.'
        echo "Enabling Arch multilib for Steam. Backup at $conf.bak-$stamp"
        run sudo sed -i".bak-$stamp" -e "\$a\\[multilib]\nInclude = $mirrors" "$conf"
    fi
fi
confirm=()
if $yes; then confirm+=(--noconfirm); fi
run sudo pacman -Syu --needed "${confirm[@]}" "${packages[@]}"

# Build Eww v0.6.0 as the desktop user. Keep the runtime libraries installed.
if ! scripts/desk --check; then
    tools=(gcc pkgconf git)
    if ! cargo --version >/dev/null 2>&1; then tools+=(rust); fi
    missing=()
    for pkg in "${tools[@]}"; do
        if ! pacman -Qq "$pkg" >/dev/null 2>&1; then missing+=("$pkg"); fi
    done
    if (( ${#missing[@]} )); then
        run sudo pacman -S --needed --asdeps "${confirm[@]}" "${missing[@]}"
    fi
    (
        src='<temporary-directory>'
        if ! $dry; then
            src=$(mktemp -d)
            trap 'rm -rf -- "$src"' EXIT
        fi
        run git clone --depth 1 --branch v0.6.0 https://github.com/elkowar/eww "$src"
        run git -C "$src" checkout --detach d87c2fdbfdc012e76d229e4e9ea3325bc0f23e89
        # Rust 1.80+ cannot infer a boxed slice type in the release's time 0.3.34.
        # Qualify the version because Eww also depends on time 0.1.
        run cargo update --manifest-path "$src/Cargo.toml" -p time@0.3.34 --precise 0.3.36
        run cargo build --manifest-path "$src/Cargo.toml" --target-dir "$src/target" \
            --release --locked -p eww --no-default-features --features x11
        run install -Dm755 "$src/target/release/eww" "$HOME/.local/lib/i3-next/bin/eww"
    )
    # Never recursively remove dependencies or target pre-existing tools.
    if (( ${#missing[@]} )); then
        run sudo pacman -Ru "${confirm[@]}" "${missing[@]}" ||
            echo 'Could not remove unused Eww build tools. Continuing setup.' >&2
    fi
fi
if $dry; then scripts/lock-policy --dry-run
else scripts/lock-policy --install; fi
run scripts/theme --prepare

# Keep existing configs and symlinks intact in timestamped backups.
link_config() {
    local src=$1 dst=$2
    if [[ $src -ef $dst ]]; then return; fi
    if [[ -e $dst || -L $dst ]]; then run mv -T "$dst" "$dst.bak-$stamp"; fi
    run ln -sT "$src" "$dst"
}
run mkdir -p "$config" "$HOME/Pictures/Screenshots"
link_config "$repo" "$config/i3-next"
link_config "$repo/i3" "$config/i3"
seed() {
    local target=$config/$2
    if [[ ! -e $target && ! -L $target ]]; then run install -Dm644 "seeds/$1" "$target"; fi
}
seed thunar.xml xfce4/xfconf/xfce-perchannel-xml/thunar.xml
seed uca.xml Thunar/uca.xml
seed zathurarc zathura/zathurarc
seed htoprc htop/htoprc
seed i3-portals.conf xdg-desktop-portal/i3-portals.conf
run scripts/mime-defaults
run xdg-user-dirs-update
if [[ ! -x $hook ]]; then
    run sudo install -Dm755 xorg/90-i3-next.sh "$hook"
fi

for name in "${snippets[@]}"; do
    dst=$xdir/$name
    if cmp -s "xorg/$name" "$dst"; then continue; fi
    if [[ -e $dst ]]; then run sudo cp -a "$dst" "$dst.bak-$stamp"; fi
    run sudo install -Dm644 "xorg/$name" "$dst"
done
if $bluetooth; then
    case $(systemctl is-enabled bluetooth.service 2>/dev/null || :) in
        masked*) echo 'Bluetooth service is masked. Keeping it masked.' ;;
        enabled) : ;;
        *) run sudo systemctl enable bluetooth.service ;;
    esac
fi
if $fresh_ly; then
    run sudo sed -i".bak-$stamp" -e 's/^border_fg = .*/border_fg = 0x0088C0D0/' \
        -e 's/^hide_version_string = .*/hide_version_string = true/' \
        -e 's/^clock = .*/clock = %H:%M/' "$etc/ly/config.ini"
fi
if [[ -z $ly_unit ]]; then
    if systemctl is-enabled --quiet getty@tty2.service 2>/dev/null; then
        run sudo systemctl disable getty@tty2.service
    fi
    run sudo systemctl enable ly@tty2.service
else
    echo "Keeping $ly_unit"
fi
if $dry; then echo 'Dry run complete. No files or services changed.'; exit; fi
scripts/doctor --setup "${packages[@]}"
echo 'Reboot when ready, then choose i3 in Ly. Keep the clone in this location.'
