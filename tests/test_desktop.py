import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from filepilot.engine import execute, history
from filepilot.planner import build_plan
from filepilot.quarantine import plan_quarantine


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

    def history_controls(self, button=None):
        from tkinter import Toplevel, ttk

        def descendants(widget):
            for child in widget.winfo_children():
                yield child
                yield from descendants(child)

        self.window.deiconify()
        (button or self.app.history_button).invoke()
        self.wait_for(lambda: not self.app.busy)
        dialog = next(
            widget for widget in self.window.winfo_children() if isinstance(widget, Toplevel)
        )
        table = next(widget for widget in descendants(dialog) if isinstance(widget, ttk.Treeview))
        review = next(
            widget
            for widget in descendants(dialog)
            if isinstance(widget, ttk.Button) and widget.cget("text") == "Review restore…"
        )
        return dialog, table, review

    def test_preview_confirmation_and_restore_select_an_older_quarantine_run(self):
        _, preview, _, apply = self.get_preview(self.app.review)
        self.assertIn("original.jpg", preview)
        self.assertIn(".filepilot-quarantine/نسخه/copy.jpg", preview)
        self.assertEqual(self.copy.read_bytes(), b"identical")
        self.assertEqual(history(self.folder), [])
        apply()
        self.wait_for(lambda: not self.app.busy)
        self.assertFalse(self.copy.exists(), self.app.status.get())
        self.assertEqual(self.keep.read_bytes(), b"identical")

        (older,) = history(self.folder)
        newer_copy = self.folder / "newer.jpg"
        newer_copy.write_bytes(b"identical")
        plan, kept, hashes = plan_quarantine(self.folder, self.keep.name, [newer_copy.name])
        newer = execute(plan, keeper=kept, hashes=hashes)

        other = self.folder / "other.pdf"
        other.write_bytes(b"other")
        plan = build_plan(self.folder, include=frozenset({other.name}))
        execute(plan)
        _, table, review = self.history_controls()
        self.assertEqual(table.get_children(), (newer["id"], older["id"]))
        self.assertEqual(table.item(older["id"], "values"), ("1", "completed", older["id"]))
        self.assertRegex(table.item(older["id"], "text"), r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
        table.selection_set(older["id"])
        self.window.update()
        _, preview, _, restore = self.get_preview(review)
        self.assertIn(older["id"], preview)
        self.assertIn("نسخه/copy.jpg", preview)
        self.assertNotIn("other.pdf", preview)
        restore()
        self.wait_for(lambda: not self.app.busy)
        self.assertEqual(self.copy.read_bytes(), b"identical")
        self.assertFalse(other.exists())
        self.assertFalse(newer_copy.exists())
        self.assertTrue(
            any(
                run.get("kind") == "quarantine" and run["status"] == "undone"
                for run in history(self.folder)
            )
        )

        dialog, table, review = self.history_controls()
        table.selection_set(older["id"])
        self.window.update()
        self.assertEqual(table.set(older["id"], "status"), "undone")
        self.assertTrue(review.instate(["disabled"]))
        dialog.destroy()

    def test_restore_preview_shows_blocker_next_to_original_path(self):
        plan, kept, hashes = plan_quarantine(
            self.folder, self.keep.name, [self.copy.relative_to(self.folder).as_posix()]
        )
        run = execute(plan, keeper=kept, hashes=hashes)
        self.copy.write_bytes(b"replacement")
        _, table, review = self.history_controls()
        self.assertEqual(table.selection(), (run["id"],))
        _, preview, _, _ = self.get_preview(review)
        self.assertIn("→ نسخه/copy.jpg\n  blocked Original path is occupied", preview)
        self.assertEqual(self.copy.read_bytes(), b"replacement")
        self.assertEqual(history(self.folder)[0]["status"], "completed")

    def organization_preview(self):
        self.app.tabs.select(1)
        self.app.preview_moves.invoke()
        self.wait_for(lambda: not self.app.busy)
        self.assertIsNotNone(self.app.organization, self.app.status.get())
        self.assertTrue(self.app.apply_moves.instate(["!disabled"]))
        return self.app.organization[0]

    def test_organize_previews_paths_and_rules_and_restores_from_history(self):
        plan = self.organization_preview()
        (move,) = plan.moves
        self.assertEqual(move.source, self.keep.name)
        rows = [self.app.moves.item(row) for row in self.app.moves.get_children()]
        self.assertTrue(
            any(
                row["text"] == move.source and tuple(row["values"]) == (move.target, move.rule)
                for row in rows
            )
        )
        _, summary, _, apply = self.get_preview(self.app.apply_moves)
        self.assertIn(move.target, summary)
        self.assertIn(move.rule, summary)
        self.assertEqual(history(self.folder), [])
        self.assertTrue(self.keep.exists())

        # Files added after preview must not be added to the confirmed plan.
        late = self.folder / "late.pdf"
        late.write_bytes(b"added later")
        apply()
        self.wait_for(lambda: not self.app.busy)
        self.assertEqual((self.folder / move.target).read_bytes(), b"identical")
        self.assertTrue(late.exists())
        self.assertFalse(self.keep.exists())

        (run,) = history(self.folder)
        _, table, review = self.history_controls(self.app.organization_history)
        self.assertEqual(table.get_children(), (run["id"],))
        _, summary, _, restore = self.get_preview(review)
        self.assertIn(move.target, summary)
        restore()
        self.wait_for(lambda: not self.app.busy)
        self.assertEqual(self.keep.read_bytes(), b"identical")
        self.assertFalse((self.folder / move.target).exists())

    def test_organize_refuses_new_destination_occupant_before_any_move(self):
        other = self.folder / "another.jpg"
        other.write_bytes(b"another")
        plan = self.organization_preview()
        _, _, _, apply = self.get_preview(self.app.apply_moves)
        target = self.folder / plan.moves[-1].target
        target.parent.mkdir()
        target.write_bytes(b"occupant")

        apply()
        self.wait_for(lambda: not self.app.busy)
        self.assertIn("destination is occupied", self.app.status.get())
        self.assertTrue(other.exists())
        self.assertTrue(self.keep.exists())
        self.assertEqual(target.read_bytes(), b"occupant")
        self.assertEqual(history(self.folder), [])

    def test_organize_rechecks_content_even_when_size_and_time_match(self):
        self.organization_preview()
        _, _, _, apply = self.get_preview(self.app.apply_moves)
        stat = self.keep.stat()
        self.keep.write_bytes(b"different")
        os.utime(self.keep, ns=(stat.st_atime_ns, stat.st_mtime_ns))

        apply()
        self.wait_for(lambda: not self.app.busy)
        self.assertIn("File content changed", self.app.status.get())
        self.assertEqual(self.keep.read_bytes(), b"different")
        self.assertEqual(history(self.folder), [])

    def test_empty_history_disables_restore(self):
        dialog, table, review = self.history_controls()
        self.assertEqual(table.get_children(), ())
        self.assertTrue(review.instate(["disabled"]))
        dialog.destroy()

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
