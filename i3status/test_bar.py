import io
import json
import os
import unittest
from unittest.mock import patch

import bar
from context_block import Context, app_title, countdown, current, cycle, fit


class BarTests(unittest.TestCase):
    @patch("bar.subprocess.Popen")
    def test_clicks(self, launch):
        bar.click(b"[")
        bar.click(b'{"name":"volume","button":4}')
        bar.click(b',{"button":5,"name":"volume"}')
        bar.click(b',{"name":"memory","button":1}')
        bar.click(b',{"name":"tztime","instance":"local","button":1}')
        bar.click(b',{"name":"cpu_usage","button":1}')
        bar.click(b',{"name":"memory","button":3}')
        commands = [call.args[0] for call in launch.call_args_list]
        self.assertEqual(len(commands), 4)
        self.assertEqual(commands[0][-1], "5%+")
        self.assertEqual(commands[1][-1], "5%-")
        self.assertIn("htop", commands[2])
        self.assertIn("--calendar", commands[3])

    def test_stream(self):
        source, writer = os.pipe()
        click, sender = os.pipe()
        body = b'[\n[{"full_text":"RAM 3 GiB"}]\n'
        os.write(writer, b'{"version":1}\n' + body)
        os.close(writer)
        with os.fdopen(source, "rb", 0) as data, os.fdopen(click, "rb") as events:
            out = io.BytesIO()
            bar.relay(data, events, out)
            header, content = out.getvalue().split(b"\n", 1)
            self.assertTrue(json.loads(header)["click_events"])
            self.assertEqual(content, body)
        os.close(sender)


class ContextTests(unittest.TestCase):
    def test_titles(self):
        node = {"window_properties": {"class": "code-oss"},
                "name": "install.sh — i3 - Code - OSS"}
        app, title = app_title(node)
        self.assertIn("VS Code", app)
        self.assertEqual(title, "install.sh — i3")
        node.update(name="user@host:~/repos/i3", window_properties={"class": "XTerm"})
        self.assertEqual(app_title(node)[1], "~/repos/i3")
        node.update(name="Example <&> - Brave", window_properties={"class": "Brave-browser"})
        self.assertEqual(app_title(node)[1], "Example <&>")

    def test_timer_and_space(self):
        timer = countdown({"phase":"Focus", "end": 1601}, 101)
        self.assertIn("25:00", timer)
        self.assertFalse(countdown({"phase":"Focus", "end":0}, 101))
        self.assertFalse(countdown({"phase":"Focus", "end":100}, 101))
        self.assertEqual(fit("", "", timer, 40, len), timer)
        self.assertEqual(fit("", "", "", 40, len), "")
        label = fit("App", "very long " * 50, timer, 40, len)
        self.assertLessEqual(len(label), 40)
        self.assertIn("…", label)
        self.assertTrue(label.endswith(timer))
        self.assertEqual(fit("App", "", timer, 1, len), "")

    def test_render(self):
        ctx = Context.__new__(Context)
        ctx.width, ctx.tray, ctx.gap = 1920, 70, 45
        ctx.left, ctx.mode_width = 160, 0
        ctx.measure = lambda text: 9 * len(text)
        ctx.clock = lambda: ""
        ctx.color = "#ffffff"
        ctx.window = {"window_properties": {"class": "Brave-browser"}, "name": "Test - Brave"}
        blocks = [{"full_text": "CPU 01%"}, {"full_text": "RAM 3.4 GiB"}]
        label = ctx.render(blocks)[0]
        right = 70 + 45 + 9 * (7 + 11)
        self.assertEqual(label["min_width"] // 2 + right, 960)
        self.assertEqual(label["align"], "center")
        self.assertEqual(label["name"], "context")
        ctx.clock = lambda: "Focus 20:44"
        ctx.window["name"] = "A" * 130
        wide = ctx.render(blocks)[0]
        self.assertNotIn("…", wide["full_text"])
        self.assertGreater(wide["min_width"], label["min_width"])
        self.assertEqual(wide["min_width"], ctx.measure(wide["full_text"]) + 32)
        ctx.left = 400
        clipped = ctx.render(blocks)[0]
        self.assertIn("…", clipped["full_text"])
        self.assertTrue(clipped["full_text"].endswith("Focus 20:44"))
        self.assertLessEqual(clipped["min_width"], ctx.width - right - ctx.left)
        ctx.clock = lambda: ""
        ctx.window = None
        self.assertEqual(ctx.render(blocks), blocks)

    def test_cycle(self):
        def node(i, kind="con"):
            return dict(id=i, type=kind, name=str(i), focused=i == 1, nodes=[],
                        floating_nodes=[], window=i if kind == "con" else None)
        root, ws, other = node(0, "root"), node(4, "workspace"), node(5, "workspace")
        root["nodes"] = [other, ws]
        other["nodes"] = [node(9)]
        ws["nodes"] = [node(1), node(2)]
        ws["floating_nodes"] = [node(3)]
        active_ws, focused = current(root)
        self.assertIs(active_ws, ws)
        self.assertEqual(cycle(ws, focused, 1), 2)
        self.assertEqual(cycle(ws, focused, -1), 3)
        with patch("context_block.tree", return_value=root):
            ctx = Context.__new__(Context)
            self.assertIn("rofi", ctx.command(1))
            self.assertEqual(ctx.command(5)[-1], "[con_id=2] focus")
            self.assertEqual(ctx.command(4)[-1], "[con_id=3] focus")


if __name__ == "__main__":
    unittest.main()
