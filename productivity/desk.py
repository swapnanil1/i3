#!/usr/bin/env python3
"""Local desktop data and actions. Only opaque IDs are passed through Eww commands."""
import calendar
import ctypes
import datetime as dt
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import re
import select
import subprocess as sp
import sys
import tempfile
import time
import uuid
from contextlib import contextmanager

HOME = Path.home()
DATA = HOME / "Documents/Productivity"
TASKS = DATA / "Tasks.md"
STATE = HOME / ".local/state/i3-companion/productivity"
TIMER = STATE / "timer.json"
ROFI = ["rofi", "-config", str(STATE.parent / "current/rofi.rasi"), "-dmenu"]
DURATIONS = {"Focus": 1500, "Short break": 300, "Long break": 900}
COLORS = ["gold", "mint", "blue", "pink"]
CHECK = re.compile(r"^(\s*[-*] \[)([xX ])(\] )(.+)$")


def setup():
    os.umask(0o077)
    for folder in (DATA, STATE):
        folder.mkdir(parents=True, exist_ok=True)
    if not TASKS.exists():
        TASKS.touch()


@contextmanager
def locked():
    with (STATE.parent / "productivity.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def save(path, text):
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as tmp:
        tmp.write(text)
    os.replace(tmp.name, path)


def notify(title, message):
    sp.run(["notify-send", "--", title, message], check=False)


def prompt(label, options=None, initial=""):
    cmd = ROFI + ["-p", label, "-filter", initial]
    if options:
        cmd += ["-no-custom"]
    result = sp.run(cmd, input="\n".join(options or []), text=True, stdout=sp.PIPE)
    if result.returncode:
        raise SystemExit
    return result.stdout.strip()


def tasks(lines):
    rows = []
    for i, line in enumerate(lines):
        match = CHECK.match(line)
        if match:
            token = hashlib.sha256(f"{i}:{line}".encode()).hexdigest()[:16]
            rows.append(dict(id=token, index=i, text=match[4], done=match[2] != " "))
    return rows


def task(action, token):
    before = TASKS.read_text()
    lines = before.splitlines()
    rows = tasks(lines)
    if action == "add":
        text = prompt("New task")
        if text:
            lines.append("- [ ] " + text)
        else:
            return
    else:
        for position, row in enumerate(rows):
            if row["id"] == token:
                break
        else:
            return
        i = row["index"]
        if action == "options":
            action = prompt("Task", ["Edit", "Move up", "Move down", "Delete"])
        match = CHECK.match(lines[i])
        if action == "toggle":
            lines[i] = match[1] + (" " if row["done"] else "x") + match[3] + match[4]
        elif action == "Edit":
            text = prompt("Edit task", initial=row["text"])
            if not text:
                return
            lines[i] = lines[i][:match.start(4)] + text
        elif action in ("Move up", "Move down"):
            other = position + (-1 if action == "Move up" else 1)
            if not 0 <= other < len(rows):
                return
            j = rows[other]["index"]
            lines[i], lines[j] = lines[j], lines[i]
        elif action == "Delete":
            if prompt("Delete task?", ["Cancel", "Delete"]) != "Delete":
                return
            del lines[i]
    with locked():
        if TASKS.read_text() != before:
            return notify("Task list changed", "Please retry your edit.")
        save(TASKS, "\n".join(lines) + "\n")


def notes():
    for path in sorted(DATA.glob("Note-*.md"), key=lambda p: p.stat().st_mtime, reverse=True):
        if not re.fullmatch(r"Note-[a-f0-9]{12}", path.stem):
            continue
        color = STATE / path.stem
        tone = color.read_text() if color.exists() else COLORS[int(path.stem[-1], 16) % 4]
        yield dict(id=path.stem, text=path.read_text().strip()[:360], tone=tone)


def note(token):
    new = not token
    if new:
        token = "Note-" + uuid.uuid4().hex[:12]
    if not re.fullmatch(r"Note-[a-f0-9]{12}", token):
        return
    path = DATA / (token + ".md")
    before = None if new else path.read_text()
    action = "Edit" if new else prompt("Sticky note", ["Edit", "Color", "Delete"])
    if action == "Color":
        save(STATE / token, prompt("Note color", COLORS))
        return
    if action == "Delete":
        if prompt("Delete note?", ["Cancel", "Delete"]) != "Delete":
            return
    else:
        result = sp.run(["zenity", "--text-info", "--editable", "--title=Sticky note",
                         "--width=520", "--height=320", "--ok-label=Save"],
                        input=before or "", stdout=sp.PIPE, text=True)
        if result.returncode or not result.stdout.strip():
            return
    with locked():
        if (path.read_text() if path.exists() else None) != before:
            return notify("Note changed", "Please retry your edit.")
        if action == "Delete":
            path.unlink()
            (STATE / token).unlink(missing_ok=True)
        else:
            save(path, result.stdout.rstrip("\n") + "\n")


def timer(action="", now=None):
    now = time.time() if now is None else now
    message = None
    with locked():
        state = json.loads(TIMER.read_text()) if TIMER.exists() else dict(
            phase="Focus", left=1500, end=0, history={})
        end, phase = state["end"], state["phase"]
        left = max(0, math.ceil(end - now)) if end else state["left"]
        history = state["history"]
        finished = bool(end and left == 0)
        if finished or action == "skip":
            day = str(dt.date.fromtimestamp(end if finished else now))
            if finished and phase == "Focus":
                history[day] = history.get(day, 0) + 1
            long_break = finished and history.get(day, 0) % 4 == 0
            next_phase = ("Long break" if long_break else "Short break") if phase == "Focus" else "Focus"
            state.update(phase=next_phase, left=DURATIONS[next_phase], end=0)
            if finished:
                message = (phase + " complete", next_phase + " is ready.")
        elif action == "toggle":
            state.update(left=left, end=0 if end else now + left)
        elif action == "reset":
            state.update(left=DURATIONS[phase], end=0)
        if finished or action:
            save(TIMER, json.dumps(state))
            left = state["left"]
    if message:
        notify(*message)
    return dict(phase=state["phase"], clock=f"{left//60:02}:{left%60:02}",
                running=bool(state["end"]), count=history.get(str(dt.date.fromtimestamp(now)), 0),
                progress=100 * (1 - left / DURATIONS[state["phase"]]))


def month(change=0):
    today = dt.date.today()
    path = STATE / "month"
    offset = int(path.read_text()) if path.exists() else 0
    if change:
        offset = 0 if change == "today" else offset + int(change)
        save(path, str(offset))
    year, index = divmod(today.year * 12 + today.month - 1 + offset, 12)
    title = dt.date(year, index+1, 1).strftime("%B %Y")
    weeks = ["Mo Tu We Th Fr Sa Su"]
    for week in calendar.monthcalendar(year, index+1):
        weeks.append(" ".join(f"<b><u>{d:2}</u></b>" if not offset and d == today.day
                              else f"{d:2}" if d else "  " for d in week))
    return title, "\n".join(weeks)


def board():
    rows = tasks(TASKS.read_text().splitlines())
    title, days = month()
    return dict(tasks=rows, notes=list(notes()), done=sum(r["done"] for r in rows),
                clock=time.strftime("%H:%M"), total=len(rows), title=title, days=days, date=dt.date.today().strftime("%A, %d %B"))


def listen(kind):
    # Watch the directories so editors that replace files atomically also work.
    libc = ctypes.CDLL(None)
    fd = libc.inotify_init1(os.O_CLOEXEC)
    for folder in ([STATE] if kind == "timer" else [STATE, DATA]):
        if libc.inotify_add_watch(fd, os.fsencode(folder), 0x8 | 0x80 | 0x200) < 0:
            raise OSError("Cannot watch productivity files")
    previous = None
    while True:
        try:
            data = timer() if kind == "timer" else board()
            if data != previous:
                print(json.dumps(data, ensure_ascii=False), flush=True)
                previous = data
        except (FileNotFoundError, ValueError) as error:
            print(error, file=sys.stderr)
        delay = 1 if previous and previous.get("running") else 60 - time.time() % 60
        if select.select([fd], [], [], delay)[0]:
            os.read(fd, 65536)


def main(command, *args):
    setup()
    if command == "menu":
        options = {"Add task": "add", "New sticky note": "note", "Start / pause timer": "timer",
                   "Reset timer": "reset", "Skip phase": "skip", "Open productivity folder": "folder"}
        command = options[prompt("Productivity", list(options))]
    if command == "listen":
        listen(args[0])
    elif command == "note":
        note(args[0] if args else "")
    elif command == "month":
        month(args[0])
    elif command in ("timer", "skip", "reset"):
        timer("toggle" if command == "timer" else command)
    elif command == "folder":
        sp.Popen(["dolphin", str(DATA)])
    else:
        task(command, args[0] if args else "")


if __name__ == "__main__":
    main(*sys.argv[1:])
