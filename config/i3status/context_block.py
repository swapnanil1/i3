"""Focused application block for the native i3bar status stream."""
import json
import math
from pathlib import Path
import re
import subprocess
import time

ROOT = Path.home() / ".local/state/i3-companion"
APPS = {
    "code": ("󰨞", "VS Code"), "code-oss": ("󰨞", "VS Code"),
    "brave-browser": ("󰖟", "Brave"), "firefox": ("", "Firefox"),
    "chromium": ("", "Chromium"), "xterm": ("", "XTerm"),
    "dolphin": ("", "Dolphin"), "org.kde.dolphin": ("", "Dolphin"),
    "kate": ("󰈙", "Kate"), "org.kde.kate": ("󰈙", "Kate"),
    "okular": ("󰈦", "Okular"), "gwenview": ("", "Gwenview"),
    "ark": ("", "Ark"), "spectacle": ("󰹑", "Spectacle"),
    "vlc": ("󰕼", "VLC"), "mpv": ("󰐹", "mpv"),
    "steam": ("", "Steam"), "discord": ("", "Discord"),
}


def app_title(node):
    cls = (node.get("window_properties") or {}).get("class") or "Window"
    icon, app = APPS.get(cls.lower(), ("", cls))
    title = " ".join((node.get("name") or "").split())
    if cls.lower() == "xterm":
        title = re.sub(r"^[^@ ]+@[^: ]+:(?=[~/])", "", title)
    for suffix in (app, cls, "Visual Studio Code", "Code - OSS", "VLC media player", "Dolphin", "Mozilla Firefox"):
        title = re.sub(r"\s+[-–—]\s+" + re.escape(suffix) + "$", "", title, flags=re.I)
    if title.casefold() in (app.casefold(), cls.casefold()):
        title = ""
    return f"{icon}  {app}", title


def countdown(state, now):
    remaining = math.ceil(state.get("end", 0) - now)
    if remaining <= 0:
        return ""
    return f"󰔛  {state['phase']} {remaining//60:02}:{remaining%60:02}"


def walk(node):
    yield node
    for child in node["nodes"] + node["floating_nodes"]:
        yield from walk(child)


def tree():
    return json.loads(subprocess.check_output(["i3-msg", "-t", "get_tree"]))


def current(root):
    for ws in walk(root):
        if ws["type"] == "workspace" and ws["name"] != "__i3_scratch":
            for node in walk(ws):
                if node["focused"]:
                    return ws, node if node.get("window") else None
    return None, None


def cycle(ws, active, step):
    windows = [n["id"] for n in walk(ws) if n.get("window")]
    if len(windows) < 2 or not active:
        return None
    return windows[(windows.index(active["id"]) + step) % len(windows)]


def fit(app, title, timer, width, measure):
    suffix = ("    " if app and timer else "") + timer
    if title:
        prefix = app + "  •  "
        if measure(prefix + title + suffix) <= width:
            return prefix + title + suffix
        lo, hi = 0, len(title)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if measure(prefix + title[:mid] + "…" + suffix) <= width:
                lo = mid
            else:
                hi = mid - 1
        if lo >= 4:
            return prefix + title[:lo].rstrip() + "…" + suffix
    for candidate in (app + suffix, timer, app):
        if candidate and measure(candidate) <= width:
            return candidate
    return ""


class Context:
    def __init__(self):
        import gi
        gi.require_version("Pango", "1.0")
        gi.require_version("PangoCairo", "1.0")
        from gi.repository import Pango, PangoCairo
        from Xlib import display
        self.display = display.Display()
        cfg = json.loads(subprocess.check_output(["i3-msg", "-t", "get_bar_config", "bar-0"]))
        self.color = cfg["colors"]["focused_workspace_bg"]
        self.padding = cfg.get("tray_padding", 0)
        self.button_width = cfg["workspace_min_width"]
        self.mode_width = 0
        context = PangoCairo.FontMap.get_default().create_context()
        self.layout = Pango.Layout.new(context)
        self.layout.set_font_description(Pango.FontDescription.from_string(cfg["font"].removeprefix("pango:")))
        self.gap = self.measure(cfg["separator_symbol"])
        self.bars = []
        self.timer_version = self.window = None
        self.timer = {}
        self.refresh()

    def measure(self, text):
        self.layout.set_text(text, -1)
        return self.layout.get_pixel_size()[0]

    def refresh(self):
        root = tree()
        _, self.window = current(root)
        # Budget for the busiest output, including workspace borders and gaps.
        self.left = max((sum(max(self.button_width, self.measure(ws["name"]) + 12) + 2
                             for ws in walk(output) if ws["type"] == "workspace")
                         for output in root["nodes"] if output["name"] != "__i3"), default=0)
        self.bars = [n["window"] for n in walk(root)
                     if (n.get("window_properties") or {}).get("class") == "i3bar"]
        self.geometry()

    def geometry(self):
        # i3bar right-aligns its entire stream. Leave equal space on both sides
        # of the first block, including the tray children at the right edge.
        from Xlib import X, error
        dimensions = []
        for xid in self.bars:
            try:
                bar = self.display.create_resource_object("window", xid)
                width = bar.get_geometry().width
                bar.change_attributes(event_mask=X.SubstructureNotifyMask | X.StructureNotifyMask)
                edge = min((c.get_geometry().x for c in bar.query_tree().children
                            if c.get_attributes().map_state == X.IsViewable), default=width)
                dimensions.append((width, width - edge + (self.padding if edge < width else 0)))
            except error.XError:
                continue
        self.width, self.tray = min(dimensions, default=(0, 0))

    def event(self, event):
        if event.get("change") in ("resize", "default"):
            self.mode_width = self.measure("resize") + 16 if event["change"] == "resize" else 0
            return True
        node = event.get("container")
        if event.get("change") == "title" and node:
            if self.window and self.window["id"] == node["id"]:
                self.window = node
            else:
                return False
        elif event.get("change") in ("focus", "init", "empty", "move", "close", "reload", "unspecified") or "change" not in event:
            self.refresh()
        else:
            return False
        return True

    def clock(self):
        path = ROOT / "productivity/timer.json"
        try:
            version = path.stat().st_mtime_ns
            if version != self.timer_version:
                self.timer = json.loads(path.read_text())
                self.timer_version = version
            return countdown(self.timer, time.time())
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return ""

    def render(self, blocks):
        if not self.width:
            self.refresh()
            if not self.width:
                return blocks
        right = self.tray
        for block in blocks[:-1]:
            block["separator_block_width"] = self.gap
            right += self.gap
        right += sum(self.measure(b["full_text"]) for b in blocks)
        # Short labels stay centered. As text grows, keep its right edge
        # clear of CPU and let the block extend left to the workspace buttons.
        centered = self.width - 2 * right
        available = self.width - right - self.left - self.mode_width
        app, title = app_title(self.window) if self.window else ("", "")
        text = fit(app, title, self.clock(), available - 32, self.measure)
        if not text:
            return blocks
        room = min(available, max(centered, self.measure(text) + 32))
        return [dict(name="context", full_text=text, color=self.color, markup="none",
                     min_width=room, align="center", separator=False, separator_block_width=0,
                     short_text="")] + blocks

    def command(self, button):
        if button == 1:
            return ["rofi", "-config", str(ROOT / "current/rofi.rasi"), "-show", "window"]
        ws, node = current(tree())
        if not node:
            return None
        if button in (4, 5):
            target = cycle(ws, node, 1 if button == 5 else -1)
            if target:
                return ["i3-msg", "-q", f"[con_id={target}] focus"]
        if button == 3:
            from Xlib import error
            pid = "Unavailable"
            try:
                win = self.display.create_resource_object("window", node["window"])
                prop = win.get_full_property(self.display.intern_atom("_NET_WM_PID"), 0)
                if prop and len(prop.value):
                    pid = prop.value[0]
            except error.XError:
                pass
            cls = node["window_properties"].get("class", "Unknown")
            info = f"Class: {cls}\nPID: {pid}\nWorkspace: {ws['name']}\nWindow: {node['window']:#x}"
            return ["zenity", "--info", "--no-markup", "--title=Window details", "--text", info]
