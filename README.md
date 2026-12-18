# i3-next

A standalone Arch Linux workstation built on upstream i3 and Xorg. XTerm, native i3bar and i3status supply the everyday workspace. Rofi opens on demand. No compositor, custom status loops, gaming modes or display watchers.

![Nord desktop with XTerm and the Rofi launcher](docs/screenshots/launcher.png)

[Desktop](docs/screenshots/empty.png) · [Terminals](docs/screenshots/terminals.png) · [Tabs](docs/screenshots/tabbed.png) · [Files and editor](docs/screenshots/files.png) · [Notifications](docs/screenshots/notifications.png) · [Processes](docs/screenshots/monitor.png)

These are 1920×1080 Xvfb captures with sample terminal output and notifications. The machine has a limited application list and no audio server. Its readings do not measure physical hardware performance.

## Install on Arch

Use a normal user with sudo, a working network, systemd and Git. Clone or extract this project into a permanent location such as `~/i3-next`. From that directory run

```sh
./install.sh
```

Save your work and reboot after the installer completes. Choose **i3** in Ly. The physical **left Alt** key is Mod. Press **Mod+Return** to open XTerm and **Mod+Space** to find apps.

| Command | Purpose |
|---|---|
| `./install.sh --dry-run` | Inspect the planned operations without making changes |
| `./install.sh --yes` | Pass `--noconfirm` to pacman for unattended package prompts |
| `./install.sh --doctor` | Read package, session, display and kernel diagnostics |
| `./install.sh --gaming` | Install the desktop with Steam and 32-bit libraries on AMD Radeon systems |
| `./install.sh` again | Refresh the installation and regenerate the selected theme |

The installer runs a full Arch upgrade with `pacman -Syu --needed`. It enables Ly on tty2 for the next boot when needed, leaves enabled Ly instances alone and refuses competing login managers. It keeps your existing networking, shell and other desktop sessions. The standard Arch Ly PAM profile integrates GNOME Keyring.

### What changes

- The installer links `~/.config/i3-next` to the checkout and `~/.config/i3` to its i3 directory. Keep the checkout in place. Paths assume the default Arch config location.
- Conflicting links or directories are moved to adjacent `.bak-DATE-TIME-PID` backups. The installer stops on a legacy `~/.i3/config` to avoid silently loading the wrong one.
- Xorg snippets in `/etc/X11/xorg.conf.d` affect **all Xorg sessions**. Exact copies of the old project's AMD and mouse files are backed up and migrated. Unknown conflicting files require review. No Sway files are changed.
- Ly sources `/etc/X11/xinit/xinitrc.d/90-i3-next.sh` before it starts i3. This hook only applies to i3 X11 sessions for users with the i3-next profile. Remove that file when uninstalling the profile.
- Initial application settings for Thunar, Zathura and htop are copied only when missing. On first login Mousepad gets line numbers and a monospace font if it has no existing dconf preferences. These application preferences are shared across sessions. GTK appearance comes from i3's own XSettings process.
- A newly installed Ly gets a quiet clock and accent border. The original config is backed up. Existing Ly settings are preserved.
- Setup backs up the stock `/etc/pam.d/i3lock` and configures unlimited unlock retries for the installing user. See [Screen unlock](#screen-unlock).

### Desktop integrations

| Feature | Behaviour |
|---|---|
| Passwords and Keys | Open Seahorse with Mod+Space or run `seahorse`. Ly's packaged PAM hooks handle GNOME Keyring. The MATE Polkit agent handles graphical administrator prompts separately. |
| Default applications | Firefox opens web links and HTML, Thunar opens folders, Mousepad opens plain text and Zathura opens PDFs. Ristretto, mpv and Xarchiver handle common image, media and archive formats. |
| System tray | i3bar displays native XEmbed icons. Every install includes [snixembed](https://man.archlinux.org/man/snixembed.1.en) for StatusNotifier icons. Login starts the bridge before the network and Bluetooth applets. It stays running across theme changes and i3 restarts. |
| Network connections | When NetworkManager is installed, setup adds the tray applet and `nm-connection-editor`. The applet starts when NetworkManager is active at i3 login. Setup never enables NetworkManager or replaces other network services. |
| Bluetooth | A detected controller, Bluetooth rfkill entry or standard USB Bluetooth interface adds BlueZ, its utilities and Blueman. Setup enables the service for next boot unless masked. The tray applet starts if a controller and active service are present at login. Use `blueman-manager` for pairing. Rerun setup with a new adapter attached if detection originally missed it. |

If tray icons go missing, run `./install.sh --doctor` inside i3. If the StatusNotifier host check fails, run `~/.config/i3-next/scripts/tray` to start the bridge again, then reopen any affected apps. An app must provide its own tray icon. AppIndicator support is partial. Use Mod+Tab to find open windows.

The installer creates `~/.config/i3-mimeapps.list` once. It skips types with existing personal defaults or removals and leaves an existing i3 list untouched. Edit this file for later i3-specific changes. Shared MIME lists stay intact. The desktop-specific list applies when the session identifies itself as i3. Mod+B focuses Firefox or starts it.

Run `./install.sh --doctor` inside i3 to check Ly's PAM configuration, the login keyring state observed during startup and the current login and default collection states. The probe only reads Secret Service metadata. It never requests passwords, retrieves entries or unlocks collections. An unlocked startup observation cannot prove which program unlocked the collection. If the login keyring stays locked, check it in Seahorse. Automatic unlocking normally needs a password-based Ly login and matching login and keyring passwords.

To roll back, log out to a console. Move the two i3 links aside, restore the matching timestamped backups to their original names and restore the previous Xorg snippets. For snippets created on a fresh install, move them outside the Xorg config directory. Reboot. If Ly was newly enabled and you want console login again, disable `ly@tty2.service` before rebooting and restore any previously enabled tty2 getty. Packages and seeded app preferences remain installed.
If setup newly enabled Bluetooth, `sudo systemctl disable bluetooth.service` reverses the boot change. Move the generated i3 MIME list aside to fall back to shared defaults.

## Screen unlock

Press **Mod+Shift+X** to lock. Type your local password and press Enter to unlock. Empty submissions are ignored. A wrong password keeps the screen locked and can take a couple of seconds to reject. You can retry as many times as needed. Press **Escape** to clear a partially typed password.

This applies to every i3lock invocation for the installing user, including idle and suspend locks. It checks a nonempty local password using `pam_unix` without consulting or updating `pam_faillock`. Anyone at the keyboard gets unlimited attempts, so use a strong password. Other users continue through `system-auth`. Ly, sudo and console logins retain their own lockout rules.

The normal installer includes this change. To apply just the unlock policy to an existing installation, run `scripts/lock-policy --install` from the updated checkout as your desktop user. Verify with `scripts/lock-policy --check`. The change takes effect the next time you lock.

Setup requires a local account with a usable password and recognizes the stock Arch PAM rules. It stops on custom rules so you can keep your existing authentication requirements. If you later add a second factor or change login providers, revisit this password-only policy. To undo it, restore the original `/etc/pam.d/i3lock.bak-…` file printed by setup to `/etc/pam.d/i3lock` before locking again.

## Application launch environment

Select **i3** in Ly. The login hook sets `XDG_CURRENT_DESKTOP`, `XDG_SESSION_DESKTOP` and `DESKTOP_SESSION` to `i3`, and `XDG_SESSION_TYPE` to `x11`. It clears stale Wayland and Sway sockets and Wayland-only GTK, Qt and SDL settings. Applications can choose their X11 backend. Toolkit fallback lists remain intact.

At startup, i3 also sends the desktop identity, display and X authority to D-Bus and systemd user services. These services share an activation environment across sessions for the same user. Log out fully when switching desktops. A running application keeps the environment it started with.

After updating an existing checkout, rerun the installer and log back into i3. A configuration reload alone cannot update i3's inherited environment. Run `./install.sh --doctor` in XTerm to compare terminal and service settings. If an app still reports an unknown desktop, check its launch options and any shell profile overrides. Some apps only recognize specific desktop environments, and Wayland-only software requires a Wayland session.

## Screen sharing and games

Use the native Xorg session for sharing. Firefox can share a visible window or the entire display directly. [Zoom documents Xorg window sharing](https://support.zoom.com/hc/en/article?id=zm_kb&sysparm_article=KB0060596). Zoom is a separate install. The [GTK desktop portal](https://wiki.archlinux.org/title/XDG_Desktop_Portal) handles file selection but lacks ScreenCast. Clients that require that interface need a different sharing path, such as their web app in Firefox.

Open [the local sharing check](docs/share-check.html) from disk in Firefox with `firefox docs/share-check.html`. Select a source and watch the frame counter. Entire-screen capture includes notifications and anything you bring into view. A repeating preview is expected when the preview captures itself. The check never sends media or requests audio. Use **Stop sharing** to release the source.

For a Radeon PC, run `./install.sh --gaming` instead of the normal install command. Preview with `./install.sh --gaming --dry-run`. This adds [Steam](https://archlinux.org/packages/multilib/x86_64/steam/), 32-bit Mesa, RADV and PulseAudio client libraries, and Vulkan tools. If multilib is missing, the installer backs up `/etc/pacman.conf` and appends the system-wide Arch multilib repository using the existing mirror list. The change persists across normal installs. Leave multilib enabled while using those packages so they receive updates.

Steam manages [Proton](https://github.com/ValveSoftware/Proton). Start with the game's default settings. Use **Mod+Shift+Space** to float a windowed game that expects a fixed size. **Mod+F** toggles i3 fullscreen. Setup adds no launch overrides or background gaming services. The idle lock remains active unless the application inhibits it.

The gaming install also includes `lib32-libxrandr`, `lib32-libxcursor` and `lib32-libxi` for older 32-bit programs using the system X11 libraries. Steam supplies its own [runtime libraries](https://github.com/ValveSoftware/steam-runtime) for many games. [Valve's anti-cheat documentation](https://partner.steamgames.com/doc/steamhardware/proton) explains why Easy Anti-Cheat and BattlEye support still depends on each game publisher.

From the running desktop, `./install.sh --doctor --gaming` checks the optional packages, looks for a 64-bit RADV device and checks the audio services and default devices. This cannot certify individual games, anti-cheat support, meeting audio or driver stability.

## Productivity desktop

With an X11 build of Eww, Python 3 and Zenity available, login starts a desktop behind your windows on monitor 0. The launcher looks for `~/.local/lib/i3-next/eww` first, then `eww` on PATH. Supply your own binary on a fresh install. The installer does not download or compile Eww.

Press **Mod+N** to capture a task or sticky note, control the timer or open the data folder from any workspace. Switch to an empty workspace to see the desktop. Click a task checkbox to complete it, or click its text to edit, reorder or delete it. Click a sticky note to edit it, change its color or delete it. The month heading returns the calendar to today.

Tasks live in `~/Documents/Productivity/Tasks.md` as Markdown checkboxes. Each sticky note has its own `Note-*.md` file. Changes in an editor refresh the desktop automatically. Notes show a preview of up to 360 characters. Keep private information off the visible desktop when sharing your screen.

Focus sessions last 25 minutes, followed by a 5-minute break or a 15-minute break after every fourth completed session that day. Start each phase manually. The timer uses elapsed wall time including suspend. Reset restarts the current phase paused. Skip advances without credit. Session history and note colors live under `~/.local/state/i3-next/productivity`.

Run `scripts/desk stop` to hide the widgets until the next login, or `scripts/desk start` to restore them. A running timer retains its deadline while stopped and delivers any overdue notification on restart. Use `scripts/desk refresh` after changing the widget layout. Palette changes refresh the widgets automatically.

## Workspaces

| Number | New main windows |
|---|---|
| 1 | Web browsers including Firefox, Brave and Chromium |
| 2 | VS Code, Code OSS, VSCodium and JetBrains IDEs |
| 3 | Dedicated terminals opened with Mod+Shift+Enter |
| 4 | Thunar and Xarchiver |
| 5 | Chat and meetings including Discord, Signal, Slack and Zoom |
| 6 | Steam, games with steam_app IDs, Lutris and Heroic |
| 7 | Media players including mpv, VLC and Spotify |
| 8 | Documents including Zathura and LibreOffice |
| 9 | Utilities including volume, keyring and network settings |
| 10 | Spare workspace for manual use |

The rules in `i3/config` match specific X11 classes. Unmatched apps and ordinary terminals open where you are. Rofi and background launches can put a window on another workspace without switching to it. Use Mod+Tab to find it. Click to focus a window or use the keyboard.

Mod+B, I, E and G follow an existing app window even after you move it. If none exists, they switch to its workspace and launch it. Code and Steam are optional.

## Keys

If another command resets the left Alt/Win swap, press **Win+Shift+R** to restart i3 or **Win+Shift+C** to reload the config. Both shortcuts restore the swap. Once restored, use **left Alt** as Mod again.

| Keys | Action |
|---|---|
| Mod + W A S D | Focus up, left, down, right |
| Mod + J K L semicolon | Focus left, down, up, right |
| Add Shift to either group | Move the window |
| Mod + 1–0 / Shift + 1–0 with Mod | Select workspace / send window |
| Mod + Escape / U | Previous workspace / latest urgent window |
| Mod + B / I / E / G | Firefox / Code / Thunar / Steam |
| Mod + Enter / Shift+Enter | XTerm here / new XTerm on 3 |
| Mod + Space / Tab | Applications / open windows |
| Mod + F / Shift+Space | Fullscreen / floating |
| Mod + H / V / P | Split horizontally / vertically / focus parent |
| Mod + Z / X / T | Toggle split / tabs / stacking |
| Mod + Shift+Minus / Minus | Send to scratchpad / show scratchpad |
| Mod + R, then A/D or W/S | Shrink/grow width or height. Exit with Enter, Escape or Mod+R. |
| Mod + Shift + Q / C / R | Close window / reload / restart i3 |
| Mod + Shift + T / X / E | Palette / lock / session menu |
| Ctrl + Shift + Escape or Mod + Shift + Escape | Floating htop |
| Mod + Ctrl + Return | Emergency terminal on this workspace |
| Mod + C or Print / Mod + Ctrl + C / Shift + Print | Capture region / focused window / full screen |
| Mod + Ctrl + W / S / X | Raise volume / lower / mute |
| Audio and media keys | Speaker volume, microphone mute, playback |

On a fresh install, right-click a folder or the background in Thunar and choose **Open Terminal Here** to launch XTerm in that directory. The installer preserves existing `~/.config/Thunar/uca.xml` files.

XTerm uses Ctrl+Shift+C/V for the clipboard, Shift+Insert for primary selection and Ctrl+plus/minus/0 for font sizing. The default is 13 pt JetBrainsMono Nerd Font with 10 px padding. The desktop locks after 10 idle minutes and on suspend via xss-lock. DPMS turns the display off after 15 idle minutes on supported hardware.

## Palettes

| [Nord](docs/screenshots/nord.png) | [Gruvbox](docs/screenshots/gruvbox.png) | [Catppuccin Mocha](docs/screenshots/catppuccin.png) |
|---|---|---|
| ![Nord](docs/screenshots/nord.png) | ![Gruvbox](docs/screenshots/gruvbox.png) | ![Catppuccin](docs/screenshots/catppuccin.png) |
| [Tokyo Night](docs/screenshots/tokyonight.png) | [Everforest](docs/screenshots/everforest.png) | [Solarized Light](docs/screenshots/solarized.png) |
| ![Tokyo Night](docs/screenshots/tokyonight.png) | ![Everforest](docs/screenshots/everforest.png) | ![Solarized Light](docs/screenshots/solarized.png) |

Use Mod+Shift+T, or run one of these from the checkout inside i3.

```sh
scripts/theme nord large
scripts/theme solarized standard
```

The theme tool validates palette values, i3 and Rofi before atomically replacing the current theme link under `~/.local/state/i3-next`. It reloads i3, Dunst and xsettingsd, sets the root color and merges XTerm resources. Open new terminals to use changed colors. Compatible GTK apps follow the light or dark variant. Programs with private themes can differ.

Edit palette rows in the order root, background, raised surface, foreground, secondary text, accent, selection, red, green, yellow, blue, magenta and cyan. Edit source templates in the checkout. Rerun the theme command to regenerate the files.

## Displays and recovery

On AMD display hardware the installer adds the AMD Xorg driver, Mesa RADV and firmware. TearFree is enabled and variable refresh disabled. TearFree allocates additional display buffers. Browsers, media players, AI tools and games retain their own acceleration settings.

The login helper selects 144 Hz (within 0.5 Hz) only when a single connected, unrotated display is already at the preferred resolution and advertises that rate. It leaves other arrangements alone. No refresh changes run on reload, restart or palette selection. VRR capability in xrandr describes support, not necessarily use. No driver setting can guarantee that a GPU hang will never recur.

If the desktop stops responding, try **Ctrl+Shift+Escape** or **Mod+Ctrl+Return**. A keyboard grab or a stalled X server can prevent either shortcut. Try **Ctrl+Alt+F3** or another free console. Log in as the same user and run

```sh
htop
find "$XDG_RUNTIME_DIR/i3" -type s -name 'ipc-socket*'
```

Use the matching socket path in place of SOCKET. The timeout prevents a stalled i3 from holding up the console.

```sh
timeout 3 i3-msg -s SOCKET -t get_binding_state
timeout 3 i3-msg -s SOCKET restart
journalctl -k -b | grep -Ei 'amdgpu|drm|ring.*timeout|oom|watchdog'
```

Use `systemctl reboot` for an orderly reboot if the session cannot recover. After reboot, use `sudo journalctl -k -b -1` for the previous boot if a persistent journal is available. Xorg logs may be under `~/.local/share/xorg` or `/var/log`. A disappearing artifact after a redraw does not identify its cause.

## Development checks

Run as an ordinary user on Arch with the desktop packages, make and ShellCheck installed.

```sh
make check packages
make smoke
make compatibility
```

The first command checks scripts, native config parsing, all palette/size combinations, text contrast, shortcuts, simulated RandR output, mocked installer transactions and package availability in local sync databases. The smoke test additionally needs xorg-server-xvfb and xdotool. It opens an isolated X11 session and checks emergency keys, launching, theme changes and i3 restart. It skips real session startup, locking and hardware control.

`make compatibility` includes the smoke test and needs a C compiler, pkgconf, glib2, libx11 and sdl3. It checks the pixels of three StatusNotifier icons in i3bar after a client relaunch, every palette change and three i3 restarts. It also checks software-rendered SDL windows in tiled, floating, fullscreen and borderless states. It verifies focus after workspace switches and compares changing pixels captured from the window and the desktop. It never starts Steam or Proton.

No hardware measurements are implied by these tests. Ly boot, PAM authentication, suspend/resume, physical monitor sync, GPU artifacts and VRAM use under inference require a real installation.
