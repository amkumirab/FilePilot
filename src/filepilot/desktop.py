"""Desktop duplicate review, folder organization, and restore."""

import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from tkinter import StringVar, Text, Tk, Toplevel, filedialog, font, ttk

from .config import DEFAULT_RULES, load_rules
from .duplicates import find_duplicates
from .engine import execute, history, review_undo, undo, validate_plan
from .paths import FilePilotError
from .planner import build_plan
from .quarantine import plan_quarantine

TITLE = "FilePilot — Desktop"


class DuplicateWindow:
    def __init__(self, window: Tk):
        self.window = window
        self.folder = None
        self.report = None
        self.group = None
        self.keeper = None
        self.organization = None
        self.rules_file = None
        self.rules_text = StringVar(window, "Built-in rules")
        self.busy = False
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.folder_text = StringVar(window, "No folder selected")
        self.status = StringVar(window, "Choose a folder to get started.")
        self.keeper_text = StringVar(window, "Choose which file to keep.")

        window.title(TITLE)
        window.geometry("1040x660")
        window.minsize(720, 470)
        window.protocol("WM_DELETE_WINDOW", self.close)
        frame = ttk.Frame(window, padding=20)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="FilePilot", font=("Segoe UI", 22, "bold")).pack(anchor="w")

        toolbar = ttk.Frame(frame, padding=(0, 12))
        toolbar.pack(fill="x")
        self.browse = ttk.Button(toolbar, text="Choose folder…", command=self.choose_folder)
        self.browse.pack(side="left")
        ttk.Entry(toolbar, textvariable=self.folder_text, state="readonly").pack(
            side="left", fill="x", expand=True, padx=8
        )
        tabs = ttk.Notebook(frame)
        tabs.pack(fill="both", expand=True)
        self.tabs = tabs
        duplicates_tab = ttk.Frame(tabs, padding=(0, 10))
        self.duplicates_tab = duplicates_tab
        organize_tab = ttk.Frame(tabs, padding=(0, 10))
        tabs.add(duplicates_tab, text="Duplicates")
        tabs.add(organize_tab, text="Organize")
        tabs.enable_traversal()

        panes = ttk.Panedwindow(duplicates_tab, orient="horizontal")
        panes.pack(fill="both", expand=True)
        groups_panel = ttk.LabelFrame(panes, text="Duplicate groups", padding=8)
        files_panel = ttk.LabelFrame(panes, text="Files in this group", padding=8)
        panes.add(groups_panel, weight=1)
        panes.add(files_panel, weight=3)
        self.groups = self.make_table(groups_panel, ("copies", "size"), "Group", "browse")
        self.groups.heading("copies", text="Files")
        self.groups.heading("size", text="Bytes each")
        self.groups.column("copies", width=54, minwidth=40, stretch=False, anchor="e")
        self.groups.column("size", width=95, minwidth=75, stretch=False, anchor="e")
        self.groups.column("#0", width=85, minwidth=70)
        self.groups.bind("<<TreeviewSelect>>", self.show_group)

        self.files = self.make_table(files_panel, ("role",), "Relative path", "extended")
        for table in (self.groups, self.files):
            table.bind("<ButtonPress-1>", self.block_selection_while_busy)
            table.bind("<KeyPress>", self.block_selection_while_busy)
        self.files.heading("role", text="Role")
        self.files.column("role", width=90, stretch=False)
        self.files.bind("<<TreeviewSelect>>", lambda _event: self.sync_controls())

        controls = ttk.Frame(duplicates_tab, padding=(0, 12))
        controls.pack(fill="x")
        self.keep = ttk.Button(controls, text="Keep selected file", command=self.choose_keeper)
        self.keep.pack(side="left")
        self.review = ttk.Button(
            controls, text="Review selected copies…", command=self.review_copies
        )
        self.review.pack(side="left", padx=8)
        self.history_button = ttk.Button(
            controls, text="Quarantine history…", command=self.open_history
        )
        self.history_button.pack(side="right")
        self.rescan = ttk.Button(controls, text="Rescan", command=self.scan)
        self.rescan.pack(side="right", padx=(0, 8))
        ttk.Label(duplicates_tab, textvariable=self.keeper_text, wraplength=680).pack(anchor="w")
        self.build_organize_tab(organize_tab)
        ttk.Separator(frame).pack(fill="x", pady=8)
        ttk.Label(frame, textvariable=self.status, wraplength=680).pack(anchor="w")
        self.sync_controls()
        self.browse.focus_set()

    def build_organize_tab(self, tab):
        rules = ttk.Frame(tab)
        rules.pack(fill="x", pady=(0, 8))
        ttk.Label(rules, text="Rules").pack(side="left")
        ttk.Entry(rules, textvariable=self.rules_text, state="readonly").pack(
            side="left", fill="x", expand=True, padx=8
        )
        self.choose_rules = ttk.Button(
            rules, text="Choose rules file…", command=self.choose_rules_file
        )
        self.choose_rules.pack(side="left")
        self.default_rules = ttk.Button(
            rules, text="Use built-in rules", command=lambda: self.set_rules_file(None)
        )
        self.default_rules.pack(side="left", padx=(8, 0))
        table_frame = ttk.Frame(tab)
        table_frame.pack(fill="both", expand=True)
        self.moves = self.make_table(table_frame, ("destination", "rule"), "Current path", "browse")
        self.moves.configure(show="tree headings")
        self.moves.heading("destination", text="Destination")
        self.moves.heading("rule", text="Rule or skip reason")
        self.moves.column("#0", width=265, minwidth=180)
        self.moves.column("destination", width=330, minwidth=210)
        self.moves.column("rule", width=220, minwidth=140)
        controls = ttk.Frame(tab, padding=(0, 12))
        controls.pack(fill="x")
        self.preview_moves = ttk.Button(
            controls, text="Preview organization", command=self.plan_organization
        )
        self.preview_moves.pack(side="left")
        self.apply_moves = ttk.Button(
            controls, text="Review and move…", command=self.review_organization
        )
        self.apply_moves.pack(side="left", padx=8)
        self.organization_history = ttk.Button(
            controls, text="Organization history…", command=lambda: self.open_history("organize")
        )
        self.organization_history.pack(side="right")

    @staticmethod
    def make_table(parent, columns, heading, mode):
        parent.rowconfigure(0, weight=1)
        parent.columnconfigure(0, weight=1)
        table = ttk.Treeview(parent, columns=columns, selectmode=mode)
        table.heading("#0", text=heading, anchor="w")
        table.grid(row=0, column=0, sticky="nsew")
        vertical = ttk.Scrollbar(parent, orient="vertical", command=table.yview)
        horizontal = ttk.Scrollbar(parent, orient="horizontal", command=table.xview)
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        table.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        return table

    def block_selection_while_busy(self, _event):
        return "break" if self.busy else None

    def close(self):
        if not self.busy:
            self.worker.shutdown(wait=False)
            self.window.destroy()

    def work(self, status, operation, done):
        if self.busy:
            return
        self.busy = True
        self.status.set(status)
        self.sync_controls()
        future = self.worker.submit(operation)

        self.window.after(35, self.poll_work, future, done)

    def poll_work(self, future, done):
        if not future.done():
            self.window.after(35, self.poll_work, future, done)
            return
        self.busy = False
        self.sync_controls()
        try:
            done(future.result())
        except (FilePilotError, OSError, UnicodeError) as exc:
            self.status.set(str(exc))
        except Exception:
            traceback.print_exc()
            self.status.set("An unexpected error occurred. Check the console for details.")

    def sync_controls(self):
        selected = self.files.selection()
        allowed = {
            self.browse: True,
            self.rescan: self.folder is not None,
            self.history_button: self.folder is not None,
            self.choose_rules: True,
            self.default_rules: self.rules_file is not None,
            self.preview_moves: self.folder is not None,
            self.apply_moves: self.organization is not None and bool(self.organization[0].moves),
            self.organization_history: self.folder is not None,
            self.keep: self.group is not None and len(selected) == 1,
            self.review: self.keeper is not None and any(row != self.keeper for row in selected),
        }
        for button, enabled in allowed.items():
            button.state(["!disabled"] if enabled and not self.busy else ["disabled"])

    def choose_folder(self):
        folder = filedialog.askdirectory(parent=self.window, mustexist=True)
        if folder:
            self.folder = Path(folder)
            self.folder_text.set(str(self.folder))
            self.clear_organization()
            if self.tabs.select() == str(self.duplicates_tab):
                self.scan()
            else:
                self.reset_report()
                self.status.set("Preview organization to see the proposed moves.")

    def reset_report(self):
        self.report = self.group = self.keeper = None
        self.groups.delete(*self.groups.get_children())
        self.files.delete(*self.files.get_children())
        self.keeper_text.set("Choose which file to keep.")
        self.sync_controls()

    def clear_organization(self):
        self.organization = None
        self.moves.delete(*self.moves.get_children())
        self.sync_controls()

    def clear_results(self):
        self.clear_organization()
        self.reset_report()

    def choose_rules_file(self):
        selected = filedialog.askopenfilename(
            parent=self.window, title="Choose rules file", filetypes=(("TOML rules", "*.toml"),)
        )
        if selected:
            self.set_rules_file(Path(selected))

    def set_rules_file(self, config: Path | None):
        self.rules_file = config
        self.rules_text.set(str(config) if config is not None else "Built-in rules")
        self.clear_organization()
        self.status.set(
            "Preview organization with the selected rules."
            if self.folder is not None
            else "Choose a folder to preview organization."
        )

    def plan_organization(self):
        folder = self.folder
        config = self.rules_file
        self.clear_organization()

        def prepare():
            rules = load_rules(config) if config is not None else DEFAULT_RULES
            plan = build_plan(folder, rules, exclude=(config,) if config is not None else ())
            return plan, validate_plan(plan), rules

        def show(result):
            plan, _hashes, _rules = result
            self.organization = result
            for move in plan.moves:
                self.moves.insert("", "end", text=move.source, values=(move.target, move.rule))
            for skipped in plan.skipped:
                self.moves.insert(
                    "", "end", text=skipped.source, values=("Skipped", skipped.reason)
                )
            self.status.set(f"{len(plan.moves)} proposed moves · {len(plan.skipped)} skipped")
            self.sync_controls()

        self.work("Building organization preview…", prepare, show)

    def review_organization(self):
        plan, hashes, rules = self.organization
        config = self.rules_file
        lines = [
            f"Folder: {plan.root}",
            f"Rules: {config if config is not None else 'Built-in rules'}",
            f"Files to move: {len(plan.moves)}",
            "",
        ]
        lines.extend(f"{move.source}\n  → {move.target}  [{move.rule}]\n" for move in plan.moves)

        def move_files():
            if config is not None and load_rules(config) != rules:
                raise FilePilotError(
                    "Custom rules changed. Preview organization again before moving."
                )
            return execute(plan, hashes=hashes)

        def apply():
            self.clear_results()
            self.work("Applying reviewed moves…", move_files, self.show_run)

        self.confirm("Review organization", "\n".join(lines), "Move files", apply)

    def scan(self):
        folder = self.folder
        self.reset_report()
        self.work(
            "Scanning files and subfolders…",
            lambda: find_duplicates(folder, recursive=True),
            self.show_report,
        )

    def show_report(self, report):
        self.report = report
        for index, group in enumerate(report.groups):
            self.groups.insert(
                "",
                "end",
                iid=str(index),
                text=f"Group {index + 1}",
                values=(len(group.files), f"{group.size:,}"),
            )
        message = f"{len(report.groups)} duplicate groups · {report.scanned_files:,} files scanned"
        if report.errors:
            first = report.errors[0]
            message += f" · {len(report.errors)} errors. {first.source!r}: {first.message}"
        self.status.set(message)
        if report.groups:
            self.groups.selection_set("0")
            self.groups.focus("0")

    def show_group(self, _event=None):
        if self.busy:
            return
        selection = self.groups.selection()
        self.group = self.report.groups[int(selection[0])] if self.report and selection else None
        self.keeper = None
        self.keeper_text.set("Select a file, then choose Keep selected file.")
        self.files.delete(*self.files.get_children())
        if self.group:
            measure = font.nametofont("TkDefaultFont", root=self.window).measure
            width = max(300, max(measure(path) for path in self.group.files) + 32)
            self.files.column("#0", width=width, minwidth=width)
            for index, path in enumerate(self.group.files):
                self.files.insert("", "end", iid=str(index), text=path)
        self.sync_controls()

    def choose_keeper(self):
        (self.keeper,) = self.files.selection()
        path = self.group.files[int(self.keeper)]
        for row in self.files.get_children():
            self.files.set(row, "role", "Keep" if row == self.keeper else "")
        self.files.selection_remove(self.keeper)
        self.keeper_text.set(
            f"Keep {path}  |  Select copies to review. Use Ctrl for multiple files."
        )
        self.files.focus_set()
        self.sync_controls()

    def review_copies(self):
        group = self.group
        folder = self.report.root
        keeper = group.files[int(self.keeper)]
        copies = [group.files[int(row)] for row in self.files.selection() if row != self.keeper]

        def prepare():
            plan, kept, hashes = plan_quarantine(folder, keeper, copies)
            if hashes[0] != group.sha256:
                raise FilePilotError(
                    "File content changed since the scan. Rescan before moving copies."
                )
            return plan, kept, hashes

        def preview(result):
            plan, kept, hashes = result
            lines = [f"Folder: {plan.root}", f"Keep: {keeper}", ""]
            lines.extend(f"{move.source}\n  → {move.target}\n" for move in plan.moves)

            def apply():
                self.clear_results()
                self.work(
                    "Moving copies to quarantine…",
                    lambda: execute(plan, keeper=kept, hashes=hashes),
                    self.show_run,
                )

            self.confirm("Review quarantine", "\n".join(lines), "Move to quarantine", apply)

        self.work("Checking selected copies…", prepare, preview)

    def open_history(self, kind="quarantine"):
        folder = self.folder
        label = "Quarantine" if kind == "quarantine" else "Organization"

        def read_runs():
            return [run for run in history(folder) if run.get("kind", "organize") == kind]

        self.work(
            f"Loading {label.lower()} history…",
            read_runs,
            lambda runs: self.show_history(folder, runs, kind, label),
        )

    def show_history(self, folder, runs, kind, label):
        self.status.set(f"{len(runs)} {label.lower()} runs")
        dialog = Toplevel(self.window)
        dialog.title(f"{label} history")
        dialog.transient(self.window)
        dialog.geometry("800x400")
        dialog.minsize(580, 280)

        frame = ttk.Frame(dialog, padding=16)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text=str(folder), wraplength=680).pack(anchor="w", pady=(0, 8))
        table_frame = ttk.Frame(frame)
        table_frame.pack(fill="both", expand=True)
        table = self.make_table(table_frame, ("files", "status", "id"), "Time (local)", "browse")
        table.configure(show="tree headings")
        table.heading("files", text="Files")
        table.heading("status", text="Status")
        table.heading("id", text="Run ID")
        table.column("#0", width=168, minwidth=145, stretch=False)
        table.column("files", width=62, minwidth=50, stretch=False, anchor="e")
        table.column("status", width=115, minwidth=95, stretch=False)
        table.column("id", width=260, minwidth=210)
        by_id = {run["id"]: run for run in runs}
        for run in runs:
            try:
                stamp = datetime.fromisoformat(run["created"]).astimezone()
                created = stamp.strftime("%Y-%m-%d %H:%M:%S")
            except ValueError:
                created = run["created"]
            table.insert(
                "",
                "end",
                iid=run["id"],
                text=created,
                values=(len(run["entries"]), run["status"].replace("_", " "), run["id"]),
            )

        footer = ttk.Frame(frame, padding=(0, 10, 0, 0))
        footer.pack(fill="x")
        detail = StringVar(dialog)
        ttk.Label(footer, textvariable=detail).pack(side="left")

        def select_run():
            rows = table.selection()
            return by_id[rows[0]] if rows else None

        def update_selection(_event=None):
            selected = select_run()
            available = selected is not None and selected["status"] != "undone"
            review.state(["!disabled"] if available else ["disabled"])
            if not runs:
                detail.set(f"No {label.lower()} runs in this folder.")
            elif selected and not available:
                detail.set("This run has already been restored.")
            else:
                detail.set("Select a run to review the paths to restore.")

        def open_preview():
            selected = select_run()
            if selected and selected["status"] != "undone":
                dialog.destroy()
                self.review_restore(folder, selected["id"], kind, label)

        close = ttk.Button(footer, text="Close", command=dialog.destroy)
        close.pack(side="right")
        review = ttk.Button(footer, text="Review restore…", command=open_preview)
        review.pack(side="right", padx=(0, 8))
        table.bind("<<TreeviewSelect>>", update_selection)
        dialog.bind("<Escape>", lambda _event: dialog.destroy())
        if runs:
            table.selection_set(runs[0]["id"])
            table.focus(runs[0]["id"])
        update_selection()
        dialog.wait_visibility()
        dialog.grab_set()
        (table if runs else close).focus_set()

    def review_restore(self, folder, run_id, kind, label):
        def prepare():
            review = review_undo(folder, run_id)
            run = review.run
            if run.get("kind", "organize") != kind or run["status"] == "undone":
                raise FilePilotError("This run is no longer available to restore.")
            return review

        def preview(review):
            lines = [f"Folder: {folder}", f"{label} run: {run_id}", ""]
            lines.extend(
                f"{entry['source']}\n  → {entry['target']}\n  "
                f"{entry['status']} {entry.get('reason', '')}\n"
                for entry in review.moves
            )

            def restore():
                self.clear_results()
                self.work(
                    "Restoring files…", lambda: undo(folder, run_id, reviewed=review), self.show_run
                )

            self.confirm("Review restore", "\n".join(lines), "Restore files", restore)

        self.work("Checking the selected run…", prepare, preview)

    def show_run(self, run):
        errors = [entry for entry in run["entries"] if entry.get("error")]
        message = f"Run {run['id']} · {run['status'].replace('_', ' ')}. Refresh the preview."
        if errors:
            message += f" {len(errors)} errors. {errors[0]['source']!r}: {errors[0]['error']}"
        self.status.set(message)

    def confirm(self, title, summary, label, action):
        self.status.set("Review the paths and confirm to continue.")
        dialog = Toplevel(self.window)
        dialog.title(title)
        dialog.transient(self.window)
        dialog.geometry("720x420")
        dialog.minsize(500, 300)
        frame = ttk.Frame(dialog, padding=16)
        frame.pack(fill="both", expand=True)
        text = Text(frame, wrap="word", height=12, padx=8, pady=8)
        bar = ttk.Scrollbar(frame, orient="vertical", command=text.yview)
        text.configure(yscrollcommand=bar.set)
        text.insert("1.0", summary)
        text.configure(state="disabled")
        text.grid(row=0, column=0, sticky="nsew")
        bar.grid(row=0, column=1, sticky="ns")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        buttons = ttk.Frame(frame, padding=(0, 12, 0, 0))
        buttons.grid(row=1, column=0, sticky="e")

        def cancel_review():
            dialog.destroy()
            self.status.set("Review cancelled.")

        cancel = ttk.Button(buttons, text="Cancel", command=cancel_review)
        cancel.pack(side="left", padx=8)

        def accept():
            dialog.destroy()
            action()

        ttk.Button(buttons, text=label, command=accept).pack(side="left")
        dialog.protocol("WM_DELETE_WINDOW", cancel_review)
        dialog.bind("<Escape>", lambda _event: cancel_review())
        dialog.wait_visibility()
        dialog.grab_set()
        cancel.focus_set()


def main() -> int:
    window = Tk()
    DuplicateWindow(window)
    window.mainloop()
    return 0
