import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from filepilot.engine import execute, history
from filepilot.planner import build_plan


@unittest.skipUnless(os.name == "nt", "Windows desktop integration")
class DesktopTests(unittest.TestCase):
    def setUp(self):
        from tkinter import Tk

        from filepilot.desktop import DuplicateWindow

        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name).resolve()
        self.keep = self.folder / "original.jpg"
        self.copy = self.folder / "نسخه" / "copy.jpg"
        self.copy.parent.mkdir()
        self.keep.write_bytes(b"identical")
        self.copy.write_bytes(b"identical")
        self.window = Tk()
        self.addCleanup(self.window.destroy)
        self.window.withdraw()
        self.app = DuplicateWindow(self.window)
        self.addCleanup(self.app.worker.shutdown)
        with patch("filepilot.desktop.filedialog.askdirectory", return_value=str(self.folder)):
            self.app.browse.invoke()
        self.wait_for(lambda: self.app.group is not None)
        self.app.files.selection_set("0")
        self.window.update()
        self.app.keep.invoke()
        self.app.files.selection_set("1")
        self.window.update()

    def wait_for(self, condition):
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            self.window.update()
            if condition():
                return
            time.sleep(0.01)
        self.fail(f"Desktop is not ready: {self.app.status.get()}")

    def get_preview(self, button):
        confirmed = []
        with patch.object(self.app, "confirm", side_effect=lambda *args: confirmed.append(args)):
            button.invoke()
            self.wait_for(lambda: not self.app.busy)
        self.assertEqual(len(confirmed), 1, self.app.status.get())
        return confirmed[0]

    def test_preview_confirmation_and_restore_select_the_quarantine_run(self):
        _, preview, _, apply = self.get_preview(self.app.review)
        self.assertIn("original.jpg", preview)
        self.assertIn(".filepilot-quarantine/نسخه/copy.jpg", preview)
        self.assertEqual(self.copy.read_bytes(), b"identical")
        self.assertEqual(history(self.folder), [])
        apply()
        self.wait_for(lambda: not self.app.busy)
        self.assertFalse(self.copy.exists(), self.app.status.get())
        self.assertEqual(self.keep.read_bytes(), b"identical")

        other = self.folder / "other.pdf"
        other.write_bytes(b"other")
        plan = build_plan(self.folder, include=frozenset({other.name}))
        execute(plan)
        _, preview, _, restore = self.get_preview(self.app.restore)
        self.assertIn("نسخه/copy.jpg", preview)
        self.assertNotIn("other.pdf", preview)
        restore()
        self.wait_for(lambda: not self.app.busy)
        self.assertEqual(self.copy.read_bytes(), b"identical")
        self.assertFalse(other.exists())
        self.assertTrue(
            any(
                run.get("kind") == "quarantine" and run["status"] == "undone"
                for run in history(self.folder)
            )
        )

    def test_review_rejects_files_that_both_changed_after_scan(self):
        self.keep.write_bytes(b"changed")
        self.copy.write_bytes(b"changed")
        with patch.object(self.app, "confirm") as confirmation:
            self.app.review.invoke()
            self.wait_for(lambda: not self.app.busy)
            confirmation.assert_not_called()
        self.assertIn("Rescan", self.app.status.get())
        self.assertEqual(history(self.folder), [])
        self.assertEqual(self.copy.read_bytes(), b"changed")
