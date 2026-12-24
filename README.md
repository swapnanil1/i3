# i3-next

## Keyboard shortcuts

**Mod is the physical left Alt key.** Right Win also works. Press **Mod + Enter** for a terminal or **Mod + Space** to find an app.

| Keys | Action |
|---|---|
| Mod + W / A / S / D | Focus up / left / down / right |
| Mod + Shift + W / A / S / D | Move the window in that direction |
| Mod + R, then A / D or W / S | Shrink or grow width or height. Exit with Enter, Escape or Mod + R |
| Mod + 1–0 | Switch to workspace 1–10 |
| Mod + Shift + 1–0 | Send the window to workspace 1–10 |
| Mod + Escape | Return to the previous workspace |
| Mod + Tab | Find an open window with Rofi |
| Mod + Shift + Q | Close the focused window |
| Mod + H / V | Split horizontally / vertically |
| Mod + E / X / T | Toggle split direction / use tabs / stack windows |
| Mod + F | Toggle fullscreen |
| Mod + Shift + Space | Toggle floating |
| Mod + Ctrl + Space | Switch focus between floating and tiled windows |
| Mod + P | Focus the parent container |
| Mod + Shift + Minus / Mod + Minus | Send to scratchpad / show scratchpad |
| Mod + N | Open the productivity menu |
| Mod + C | Select a screenshot region with Flameshot |
| Mod + Ctrl + W / S / X | Raise volume / lower volume / mute |
| Mod + Shift + X | Lock the screen |
| Mod + Shift + C / R / E | Reload config / restart i3 / confirm logout |

The arrow keys and i3’s **J / K / L / semicolon** also work for focus, movement and resizing. The home row directions are left, down, up and right. Hardware volume and microphone mute keys work too.

## What this adds to i3

- **Eww desktop** — Open an empty workspace for Markdown tasks, sticky notes, a Pomodoro timer, clock and calendar. Mod + N works from any workspace. Files live in `~/Documents/Productivity/`.
- **Interactive i3bar** — The middle shows the focused app, title and running timer. Click to switch windows, right-click for details or scroll to cycle windows. Click RAM for htop, scroll over volume or click the clock for a calendar.
- **Six themes** — Run `scripts/theme` to pick a [palette](docs/guide.md#palettes) for i3, XTerm, Rofi, notifications and widgets. Standard and large sizes are available.
- **Desktop services** — Dunst handles notifications, GNOME Keyring stores credentials, and the tray supports network and Bluetooth controls when available.

## Defaults

- Left Alt and left Win swap roles so Mod sits under your thumb on a 60% keyboard. If the swap resets, press **Win + Shift + C** to restore it.
- You choose the workspace. New windows normally open where you are, and focus follows the pointer. No apps have assigned workspaces.
- XTerm uses Ctrl + Shift + C / V for copy and paste. Thunar’s **Open Terminal Here** opens XTerm in the selected folder on fresh setups.
- Brave is preferred when available, with Firefox as fallback. Mousepad, Zathura and mpv handle text, PDFs and media. Existing personal defaults take priority.
- The screen locks after 10 idle minutes and on suspend. The desktop runs on Xorg without a compositor.

## Install on Arch Linux

Use a regular user with sudo. Keep the checkout in place because the installer links your i3 config to it.

```sh
git clone https://github.com/swapnanil1/i3.git ~/i3-next
cd ~/i3-next
./install.sh --dry-run
./install.sh
```

Setup upgrades packages, configures Ly, installs system-wide Xorg settings and adjusts i3lock authentication for your user. Review the [setup and recovery guide](docs/guide.md) for backups, rollback and optional Radeon gaming support.

**Eww is optional.** Supply an X11 build on PATH or at `~/.local/lib/i3-next/eww` to enable the widgets at login. The installer supplies Python and Zenity.

Reboot, select **i3** in Ly and run `./install.sh --doctor` from the checkout inside your session.
