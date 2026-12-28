"""Mocked session-wrapper, env attach/detach, and installer tests."""
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]


def write_exec(path: Path, body: str) -> None:
    path.write_text("#!/usr/bin/env bash\n" + body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


class SessionWrapperTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="i3-companion-test-")
        self.home = Path(self.tmp.name)
        self.bin = self.home / "bin"
        self.bin.mkdir()
        self.runtime = self.home / "run"
        self.runtime.mkdir(mode=0o700)
        self.log = self.home / "calls.log"
        companion = self.home / ".config/i3-companion"
        (companion / "session").mkdir(parents=True)
        (companion / "scripts").mkdir(parents=True)
        shutil.copy2(REPO / "session/env", companion / "session/env")
        write_exec(companion / "scripts/desk", f'echo "desk:$*" >> "{self.log}"\n')

        write_exec(self.bin / "pgrep", 'exit 1\n')
        write_exec(self.bin / "kreadconfig6", 'printf "Bibata-Modern-Ice\\n"\n')
        write_exec(self.bin / "dbus-update-activation-environment",
                   f'echo "dbus:$*" >> "{self.log}"\n')
        write_exec(self.bin / "systemctl", f'echo "systemctl:$*" >> "{self.log}"\n')
        write_exec(self.bin / "i3",
                   f'cat "$XDG_RUNTIME_DIR/i3-cursor.Xresources" > "{self.home}/cursor.seen"\n'
                   f'echo "i3:$*" >> "{self.log}"\n')

    def tearDown(self):
        self.tmp.cleanup()

    def base_env(self, **extra):
        env = {
            "HOME": str(self.home),
            "XDG_CONFIG_HOME": str(self.home / ".config"),
            "XDG_RUNTIME_DIR": str(self.runtime),
            "PATH": f"{self.bin}:{os.environ['PATH']}",
            "DISPLAY": ":0",
            "XAUTHORITY": str(self.home / ".Xauthority"),
        }
        env.update(extra)
        return env

    def test_refuses_when_wayland_display_is_set(self):
        res = subprocess.run(
            [str(REPO / "session/i3-desktop")],
            env=self.base_env(WAYLAND_DISPLAY="wayland-0"),
            capture_output=True, text=True,
        )
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("Log out", res.stderr)

    def test_refuses_when_plasma_is_running(self):
        write_exec(self.bin / "pgrep", 'exit 0\n')
        res = subprocess.run(
            [str(REPO / "session/i3-desktop")],
            env=self.base_env(),
            capture_output=True, text=True,
        )
        self.assertNotEqual(res.returncode, 0)

    def test_attaches_and_detaches_env_and_cleans_up(self):
        res = subprocess.run(
            [str(REPO / "session/i3-desktop")],
            env=self.base_env(),
            capture_output=True, text=True,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        log_lines = self.log.read_text().splitlines()
        dbus_lines = [line for line in log_lines if line.startswith("dbus:")]
        self.assertEqual(len(dbus_lines), 2, log_lines)

        attach, detach = dbus_lines
        for token in (
            "DISPLAY=:0",
            "XDG_CURRENT_DESKTOP=i3",
            "XDG_SESSION_DESKTOP=i3",
            "DESKTOP_SESSION=i3",
            "XDG_SESSION_TYPE=x11",
            "QT_QPA_PLATFORMTHEME=kde",
            "QT_QPA_PLATFORM=xcb",
            "XDG_MENU_PREFIX=plasma-",
            "GDK_BACKEND=x11",
            "SDL_VIDEODRIVER=x11",
            "SDL_VIDEO_DRIVER=x11",
            "ELECTRON_OZONE_PLATFORM_HINT=x11",
            "MOZ_ENABLE_WAYLAND=0",
            "WAYLAND_DISPLAY=",
            "SWAYSOCK=",
        ):
            self.assertIn(token, attach)

        for key in (
            "DISPLAY=", "XAUTHORITY=", "XDG_CURRENT_DESKTOP=",
            "XDG_SESSION_DESKTOP=", "DESKTOP_SESSION=", "XDG_SESSION_TYPE=",
            "QT_QPA_PLATFORMTHEME=", "QT_QPA_PLATFORM=", "XDG_MENU_PREFIX=",
            "GDK_BACKEND=", "SDL_VIDEODRIVER=", "SDL_VIDEO_DRIVER=",
            "ELECTRON_OZONE_PLATFORM_HINT=", "MOZ_ENABLE_WAYLAND=",
            "XCURSOR_THEME=", "XCURSOR_SIZE=", "WAYLAND_DISPLAY=", "SWAYSOCK=",
        ):
            self.assertIn(key, detach)

        self.assertTrue(any("desk:stop" in line for line in log_lines))
        portal_stops = [i for i, line in enumerate(log_lines) if "plasma-xdg-desktop-portal-kde.service" in line]
        i3_index = next(i for i, line in enumerate(log_lines) if line.startswith("i3:"))
        self.assertTrue(any(i < i3_index for i in portal_stops), log_lines)
        self.assertTrue(any(i > i3_index for i in portal_stops), log_lines)
        self.assertFalse((self.runtime / "i3-cursor.Xresources").exists())
        cursor = (self.home / "cursor.seen").read_text()
        self.assertIn("Xcursor.theme: Bibata-Modern-Ice", cursor)

    def test_sanitizes_invalid_cursor_values(self):
        write_exec(self.bin / "kreadconfig6", 'printf "bad;value\\n"\n')
        res = subprocess.run(
            [str(REPO / "session/i3-desktop")],
            env=self.base_env(),
            capture_output=True, text=True,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        cursor = (self.home / "cursor.seen").read_text()
        self.assertIn("Xcursor.theme: breeze_cursors", cursor)
        self.assertIn("Xcursor.size: 24", cursor)

    def test_packages_avoid_conflicting_non_kde_stack(self):
        pkgs = {
            line.strip()
            for line in (REPO / "packages/i3.txt").read_text().splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        }
        forbidden = {
            "gnome-keyring", "seahorse", "mate-polkit", "ly",
            "thunar", "mousepad", "xsettingsd", "network-manager-applet",
            "blueman", "pavucontrol", "flameshot", "zathura", "ristretto", "xarchiver",
        }
        self.assertEqual(pkgs & forbidden, set())
        required = {
            "dolphin", "kate", "ark", "gwenview", "okular", "spectacle",
            "polkit-kde-agent", "xterm", "i3-wm", "xorg-xauth", "xorg-xhost",
        }
        self.assertTrue(required.issubset(pkgs))

    def test_theme_script_never_writes_plasma_or_gtk_configs(self):
        script = (REPO / "scripts/theme").read_text()
        for shared in ("kdeglobals", "kcminputrc", "gtk-3.0", "gtk-4.0", "qt6ct", "gsettings", "dconf", "xsettingsd"):
            self.assertNotIn(shared, script)


if __name__ == "__main__":
    unittest.main()
