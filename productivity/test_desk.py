import datetime as dt
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import desk


class Desktop(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        paths = patch.multiple(desk, DATA=root, TASKS=root / "Tasks.md",
                               STATE=root / "state", TIMER=root / "state/timer.json")
        paths.start()
        self.addCleanup(paths.stop)
        mask = os.umask(0o077)
        self.addCleanup(os.umask, mask)
        desk.setup()

    @patch("desk.prompt")
    def test_markdown(self, prompt):
        desk.TASKS.write_text("# Today\n- [ ] One\n")
        prompt.return_value = "It's \"two\" & $(date) < >"
        desk.task("add", "")
        row = desk.board()["tasks"][1]
        self.assertEqual(row["text"], prompt.return_value)
        prompt.return_value = "Move up"
        desk.task("options", row["id"])
        self.assertEqual(desk.board()["tasks"][0]["text"], row["text"])
        desk.task("toggle", desk.board()["tasks"][0]["id"])
        self.assertEqual(desk.board()["done"], 1)
        self.assertTrue(desk.TASKS.read_text().startswith("# Today\n- [x]"))
        prompt.side_effect = ["Edit", "Revised", "Delete", "Delete"]
        desk.task("options", desk.board()["tasks"][0]["id"])
        self.assertEqual(desk.board()["tasks"][0]["text"], "Revised")
        desk.task("options", desk.board()["tasks"][0]["id"])
        self.assertEqual(desk.board()["total"], 1)

    @patch("desk.prompt")
    @patch("desk.sp.run")
    def test_notes(self, run, prompt):
        run.return_value.returncode = 0
        run.return_value.stdout = "Two\nlines with $ and '"
        desk.note("")
        note = desk.board()["notes"][0]
        self.assertEqual(note["text"], run.return_value.stdout)
        prompt.side_effect = ["Color", "mint", "Delete", "Delete"]
        desk.note(note["id"])
        self.assertEqual(desk.board()["notes"][0]["tone"], "mint")
        desk.note(note["id"])
        self.assertFalse(desk.board()["notes"])

    @patch("desk.notify")
    def test_timer(self, notify):
        now = dt.datetime(2026, 12, 18, 9).timestamp()
        desk.timer("toggle", now)
        self.assertEqual(desk.timer("toggle", now+60)["clock"], "24:00")
        self.assertEqual(desk.timer(now=now+120)["clock"], "24:00")
        desk.timer("reset", now+120)
        for i in range(4):
            now += 2000
            desk.timer("toggle", now)
            done = desk.timer(now=now+1501)
            self.assertFalse(done["running"])
            self.assertEqual(done["clock"], "15:00" if i == 3 else "05:00")
            self.assertEqual(desk.timer(now=now+1502)["count"], i+1)
            desk.timer("skip", now+1503)
        self.assertEqual(notify.call_count, 4)
        self.assertEqual(desk.timer(now=now+86400)["count"], 0)

    def test_month(self):
        today = desk.month()
        self.assertNotEqual(today, desk.month(1))
        self.assertEqual(today, desk.month("today"))


if __name__ == "__main__":
    unittest.main()
