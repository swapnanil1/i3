# i3 (KDE Plasma companion)

**Version: 0.1.0-dev · Arch Linux · Branch: `kde-companion`**

Use **KDE Plasma (Wayland, `plasma-login-manager`)** as your daily desktop.
Switch to **i3 (X11)** when you want minimal CPU usage, lowest overhead, or
keyboard-driven tiling — while keeping your Plasma apps, KWallet credentials,
cursor theme, and appearance intact.

## How the two sessions fit together

| Area | KDE Plasma (primary) | i3 (KDE companion) |
| --- | --- | --- |
| Session | Wayland (`plasmashell` / KWin) | X11 (`i3`, no compositor) |
| Login | Existing `plasma-login-manager` | Adds **i3 (KDE companion)** in `/usr/share/xsessions/` |
| Apps | Your installed KDE apps | Same KDE apps (`dolphin`, `kate`, `ark`, `gwenview`, `okular`, `spectacle`, `kcmshell6`) + `xterm` |
| Wallet | KWallet | Same KWallet via `/usr/lib/pam_kwallet_init` (no `gnome-keyring`) |
| Polkit | Plasma's agent | Reuses `/usr/lib/polkit-kde-authentication-agent-1` on X11 (with `xorg-xauth` + `xorg-xhost` for `pkexec` admin GUIs like Timeshift) |
| Portals | Plasma's own backend | Scoped `i3-portals.conf` (KDE Settings/FileChooser, GTK fallback) |
| Cursor | Managed in Plasma | Read from `kcminputrc` at login into Xresources (never written) |
| Themes | Managed in Plasma | i3/rofi/dunst/xterm/Eww only via atomic symlink in `~/.local/state/i3-companion/current/` |
| Network / BT | Existing Plasma services | `kcmshell6 kcm_networkmanagement` / `nmcli --ask` (no extra tray daemons) |
| Widgets | Plasma shell | Eww productivity desk (`Mod+N`) |

**Log out of Plasma fully before entering i3.** The `i3-desktop` wrapper
refuses to start while `plasmashell`, `kwin_wayland`, `kwin_x11`, or another
`i3` instance is running for your user.

On login, `i3-desktop` **attaches** X11/KDE session environment variables to
D-Bus and systemd (`DISPLAY`, `XAUTHORITY`, `XDG_CURRENT_DESKTOP=i3`,
`XDG_SESSION_DESKTOP=i3`, `DESKTOP_SESSION=i3`, `XDG_SESSION_TYPE=x11`,
`QT_QPA_PLATFORMTHEME=kde`, `QT_QPA_PLATFORM=xcb`, `XDG_MENU_PREFIX=plasma-`,
`GDK_BACKEND=x11`, `SDL_VIDEODRIVER=x11`, `SDL_VIDEO_DRIVER=x11`,
`ELECTRON_OZONE_PLATFORM_HINT=x11`, `MOZ_ENABLE_WAYLAND=0`, `XCURSOR_*`) and
clears `WAYLAND_DISPLAY`/`SWAYSOCK`. On exit, it stops its daemons and portal
backends and **detaches (unsets) every one of those keys** so Plasma Wayland
starts cleanly.

## Install

Start from a working Arch Linux KDE Plasma installation with
`plasma-login-manager`.

```sh
./install.sh --dry-run
./install.sh
```

| Flag | Purpose |
| --- | --- |
| `--dry-run` | Print planned actions without modifying packages or files |
| `--yes` | Pass `--noconfirm` to pacman |
| `--doctor` | Run read-only checks (run inside i3 for live session checks) |

### Out-of-the-box system tweaks (safe alongside Plasma Wayland)

- **`/etc/X11/xorg.conf.d/20-amdgpu.conf`** (AMD only): `TearFree "true"`,
  `VariableRefresh "false"`. Ignored by Plasma Wayland; prevents tearing
  without a compositor on X11. Custom/conflicting configs are never overwritten.
- **`/etc/X11/xorg.conf.d/40-libinput.conf`**: flat mouse acceleration profile.
  Ignored by Plasma Wayland.
- **`/etc/pam.d/i3lock`** (`scripts/lock-policy`): unlimited password retries
  scoped to your user and `i3lock` only (`kscreenlocker` is untouched). Refuses
  to edit non-stock `system-auth` or customized `i3lock` PAM files.

No display manager is installed or replaced. No `~/.bashrc`, `kdeglobals`, GTK
settings, existing browser flags, or generic `portals.conf` are modified.

On a fresh setup (no existing `~/.config/brave-flags.conf` or Brave profile),
the installer seeds `~/.config/brave-flags.conf` with
`--password-store=kwallet6` and `--ozone-platform-hint=auto` so Brave uses the
same KWallet backend across Plasma Wayland and i3 X11 (`auto` picks Wayland in
Plasma and X11 in i3 because `i3-desktop` unsets `WAYLAND_DISPLAY`). Existing
Brave profiles are left untouched.

## Keyboard shortcuts

**Mod is physical left Alt** (right Super also works).

| Keys | Action |
| --- | --- |
| `Mod + Return` | Open `xterm` |
| `Mod + Space` | App launcher (`rofi`) |
| `Mod + Tab` | Window switcher (`rofi`) |
| `Mod + E` (or `Win + E`) | Open `dolphin` |
| `Mod + C` / `Print` | Region screenshot (`spectacle -r`) |
| `Mod + N` | Eww productivity desk menu |
| `Mod + Shift + T` | Theme picker (6 palettes) |
| `Mod + Shift + X` | Lock (`i3lock`) |
| `Mod + Shift + E` | Session menu (lock, reload, restart, logout, reboot, power off) |
| `Mod + W/A/S/D` (or `J/K/L/;` / Arrows) | Focus (`+Shift` to move) |
| `Mod + R` | Resize mode |
| `Mod + 1–0` | Workspaces (`+Shift` to move window) |
| `Mod + Escape` | Previous workspace |
| `Mod + H / V / Z / X / T` | Split / toggle split / tabbed / stacked |
| `Mod + F` / `Mod + Shift + Space` | Fullscreen / floating |
| `Mod + Shift + -` / `Mod + -` | Send to / show scratchpad |
| `Mod + Ctrl + W / S / X` | Volume up / down / mute (`wpctl`) |
| `Mod + Shift + C / R` | Reload config / restart i3 |

## Structure

```text
config/         i3, i3status (custom bar.py), rofi, dunst, xterm
productivity/   Eww desktop (tasks, sticky notes, Pomodoro)
session/        i3-desktop wrapper, .desktop entry, env, scoped portals.conf
scripts/        session-start, theme, power, desk, display, lock-policy, doctor, tray, wallet-check
themes/         6 palettes + appearance/desk templates
xorg/           20-amdgpu.conf (AMD TearFree), 40-libinput.conf (flat mouse accel)
packages/       i3.txt (lean Arch repo additions)
tests/          test_session.py (mocked install/env/cleanup checks)
```

Generated theme files live in `~/.local/state/i3-companion/current/`. Installed
copy lives in `~/.local/share/i3-companion/` with backups in
`~/.local/state/i3-companion/backups/`.

## Verify after installing

```sh
make check
./install.sh --doctor
```

Check keyring continuity in **both** Plasma and i3:

```sh
~/.config/i3-companion/scripts/wallet-check
```

Then verify a full **Plasma → i3 → Plasma** cycle:
1. Confirm `i3 (KDE companion)` appears in `plasma-login-manager`.
2. In i3: check cursor matches Plasma, `Mod+E` opens Dolphin with Plasma's theme,
   browsers/IDEs keep their logins, `Mod+Shift+X` locks/unlocks, and `Mod+C` runs Spectacle.
3. Back in Plasma: confirm `systemctl --user show-environment` has no leftover
   `XDG_CURRENT_DESKTOP=i3`, `QT_QPA_PLATFORM=xcb`, or `GDK_BACKEND=x11`.
