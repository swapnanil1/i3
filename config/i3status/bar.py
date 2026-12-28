"""Pass i3status output to i3bar and handle clicks on its named blocks."""
import json
import os
from pathlib import Path
import select
import subprocess
import sys

from context_block import Context

SINK = "@DEFAULT_AUDIO_SINK@"
ACTIONS = {
    ("volume", 4): ["wpctl", "set-volume", "-l", "1.0", SINK, "5%+"],
    ("volume", 5): ["wpctl", "set-volume", SINK, "5%-"],
    ("memory", 1): ["xterm", "-name", "i3-monitor", "-T", "Memory",
                    "-e", "htop", "-s", "PERCENT_MEM"],
    ("tztime", 1): ["zenity", "--calendar", "--title=Calendar"],
}


def click(line, context=None):
    # i3bar sends an opening bracket followed by comma-prefixed JSON lines.
    line = line.strip().lstrip(b",")
    if line in (b"", b"[", b"]"):
        return
    event = json.loads(line)
    action = ACTIONS.get((event.get("name"), event.get("button")))
    if context and event.get("name") == "context":
        action = context.command(event["button"])
    if action:
        return subprocess.Popen(action, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                start_new_session=True)


def relay(source, events, output, context=None, changes=None):
    header = json.loads(source.readline())
    header["click_events"] = True
    output.write(json.dumps(header).encode() + b"\n[\n")
    output.flush()
    streams = {source: b"", events: b""}
    if context:
        streams[changes] = b""
    children = []
    blocks = None
    prefix = b""
    while True:
        inputs = list(streams)
        if context:
            inputs.append(context.display)
        ready, _, _ = select.select(inputs, [], [])
        children = [child for child in children if child.poll() is None]
        dirty = False
        for stream in ready:
            if stream not in streams:
                continue
            chunk = os.read(stream.fileno(), 65536)
            if not chunk:
                return
            *lines, streams[stream] = (streams[stream] + chunk).split(b"\n")
            for line in lines:
                try:
                    if stream is events:
                        child = click(line, context)
                        if child is not None:
                            children.append(child)
                    elif stream is source:
                        if line.strip() != b"[":
                            blocks = json.loads(line.lstrip(b","))
                            dirty = True
                    else:
                        dirty |= context.event(json.loads(line))
                except (OSError, ValueError) as error:
                    print(error, file=sys.stderr)
        if context and context.display.pending_events():
            while context.display.pending_events():
                context.display.next_event()
            context.geometry()
            dirty = True
        if dirty and blocks is not None:
            frame = context.render(blocks) if context else blocks
            output.write(prefix + json.dumps(frame, separators=(",", ":")).encode() + b"\n")
            output.flush()
            prefix = b","


if __name__ == "__main__":
    config = Path.home() / ".local/state/i3-companion/current/status.conf"
    subscribe = ["i3-msg", "-m", "-t", "subscribe", '["window","workspace","output","mode"]']
    with subprocess.Popen(["i3status", "-c", config], stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, bufsize=0) as status, \
         subprocess.Popen(subscribe, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE) as changes:
        try:
            try:
                context = Context()
            except Exception as error:
                print(f"Application indicator unavailable: {error}", file=sys.stderr)
                context = None
                changes.terminate()
            relay(status.stdout, sys.stdin.buffer, sys.stdout.buffer, context, changes.stdout)
        finally:
            status.terminate()
            changes.terminate()
