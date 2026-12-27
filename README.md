# FilePilot

[![CI](https://github.com/amkumirab/FilePilot/actions/workflows/ci.yml/badge.svg)](https://github.com/amkumirab/FilePilot/actions/workflows/ci.yml)

FilePilot sorts files into folders using built-in categories or custom TOML rules.
It shows a preview before moving anything and keeps a history for undoing moves.
It also reports duplicate file content without moving or deleting files.
The `watch` command processes new files after their metadata has stayed unchanged
for a configurable interval.

The source package requires Python 3.12 or newer and has no runtime dependencies.
The standalone Windows download includes Python.
Spell out long options in full. Only `--apply` authorizes file moves in the CLI.

```text
$ filepilot scan ./inbox
Preview: 3 move(s), 1 skipped
  'invoice.pdf' -> 'Documents/invoice.pdf' ['Documents']
  'photo.png' -> 'Pictures/photo.png' ['Pictures']
  'sales.csv' -> 'Spreadsheets/sales.csv' ['Spreadsheets']
  SKIP 'notes.xyz': no matching rule
No files changed.
```

## What it does

- **Read-only previews.** Both organization and undo require `--apply` to move files.
- **Saved plans.** Review exact destinations in a JSON file, then apply them only
  after checking all source hashes and destination paths.
- **Duplicate reports.** Group same-size, same-SHA-256 files; hash only repeated
  sizes and keep hard-link aliases out of the logical byte totals.
- **Ordered rules.** Match extensions and optional filename text; the first match wins.
- **Date folders and renaming.** Use the file's modification date in templates.
- **Collision handling.** Existing and planned names get numbered alternatives,
  such as `report (2).pdf`.
- **Journaled runs.** Every attempted move is recorded in `.filepilot/runs/`.
- **Content-aware undo.** Restore original paths after checking SHA-256 hashes.
  Changed files and occupied original paths are left in place with an explanation.
- **Automation-friendly output.** `--json` and documented exit codes.
- **Local operation.** No accounts, API keys, network calls, or telemetry.

## Windows download

[Download the latest Windows x64 release](https://github.com/amkumirab/FilePilot/releases/latest).

Extract `FilePilot-VERSION-windows-x64.zip`, open PowerShell in the extracted
folder, and run:

```powershell
.\FilePilot.exe --help
.\FilePilot.exe scan "$env:USERPROFILE\Downloads"
.\FilePilot.exe watch "$env:USERPROFILE\Downloads"
```

These commands show previews. Add `--apply` to organize files. Stop watching
with Ctrl+C before using undo. No Python installation is needed for this build.
The ZIP includes sample rules, an offline guide, licenses, and build information.
Use the release's `SHA256SUMS.txt` to verify the downloaded ZIP. The executable
is unsigned. See [Windows builds and releases](docs/windows-release.md).

## Desktop file management

On Windows, double-click `FilePilot.exe` after extracting the ZIP.
From PowerShell, open the same window with `.\FilePilot.exe gui`.
From a source installation with Tcl/Tk, run `filepilot gui`.

1. Choose a folder. The review scans subfolders and groups identical files.
2. Select a group, select a file and click **Keep selected file**.
3. Select the copies to move. Hold Ctrl to select more than one. Click
   **Review selected copies** and confirm the paths before moving them.
4. To recover files, open **Quarantine history** and choose a run. Review the
   paths and any blocked files, then confirm the restore.

Open the **Organize** tab and click **Preview organization** to see current paths,
destinations, rules, and skipped items for files directly in the chosen folder.
Select **Choose rules file** to use a TOML file or **Use built-in rules** to return
to the defaults. Preview again after changing the selection. **Review and move**
checks the selected rules, source contents, and destinations before moving files.

Use **Organization history** to preview and restore an earlier run. Both history
dialogs restore only the paths marked ready in the preview. If a blocked path
becomes available, review the run again. Changes to the journal invalidate the
open review.

The desktop rules picker and these restore checks are available from source.
The published 0.7.0 ZIP uses built-in rules in the Organize tab. To use a custom
file with that ZIP, run `FilePilot.exe organize FOLDER --config rules.toml`.

The Windows build uses the same executable for the desktop and command line,
so a console window may remain open alongside the review window.

## Install from source

Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\filepilot.exe --help
```

Linux/macOS:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/filepilot --help
```

Activate the environment to use the shorter `filepilot` commands below, or use
the executable's full path. `python -m filepilot` works with the installed package
too. The distribution name is `filepilot-organizer`; it has not been published
to PyPI, so install from the checkout or a locally built wheel.

## Quick start

```bash
filepilot scan ./inbox
filepilot organize ./inbox             # preview only
filepilot organize ./inbox --apply     # actually move files
filepilot history ./inbox
filepilot undo ./inbox                 # preview restoration and blocked files
filepilot undo ./inbox --apply         # restore the latest eligible run
```

Choose a particular run with `filepilot undo ./inbox --run RUN_ID --apply`.
Undo can be retried after resolving an occupied original path. Successfully
restored entries are skipped on retry. Empty category folders are kept.

For a self-contained demonstration that only creates temporary sample files
inside this checkout's ignored `.demo/` directory:

```bash
python scripts/demo.py
```

## Save and apply a reviewed plan

```bash
filepilot plan ./inbox --output reviewed-plan.json
filepilot apply reviewed-plan.json             # validate and preview only
filepilot apply reviewed-plan.json --apply     # execute the recorded moves
filepilot history ./inbox
filepilot undo ./inbox --apply
```

Add `--config rules.toml` when creating the plan. Later application uses the exact
saved destinations and hashes, without re-reading rules or including new files.
The plan file is never overwritten. Check its absolute `root` and ordered `moves`
before applying it, especially if somebody else supplied it.

All sources and destinations are checked before the first move under the folder
lock. Missing or changed files, occupied destinations, and unsafe paths reject
the entire batch. Previews write no state; an applying preflight can create the
lock file but records no run when validation fails. Changes by other apps after
preflight can still cause a journaled partial run; `undo` remains available.
See [saved-plan format, checks, and limits](docs/saved-plans.md).

## Find duplicate files

```bash
filepilot duplicates ./inbox
filepilot duplicates ./inbox --json
filepilot duplicates ./inbox --recursive --json
```

This read-only command checks immediate regular files of any extension. Use
`--recursive` to find matches across subfolders. Reports show paths relative to
the scan root. The command groups by size before streaming SHA-256 reads and
reports matching paths and redundant logical bytes. Hidden/internal entries,
incomplete downloads, and links are skipped. Hard-link aliases are counted once when their
filesystem identity is available. Logical bytes are not a disk-space guarantee.

Unreadable subfolders and unreadable or detectably changed files are reported with exit
code `1`; other results remain available. `--json` includes `groups`, `summary`,
`skipped`, and `errors`. See [report fields and limits](docs/duplicates.md).

## Quarantine duplicate copies

Run a duplicate report to identify the file to keep and the copies to move.
Use paths relative to the folder being scanned, with forward slashes.

```powershell
filepilot quarantine ./Photos --keep 2025/photo.jpg --move Backup/photo.jpg
filepilot quarantine ./Photos --keep 2025/photo.jpg --move Backup/photo.jpg --apply
filepilot undo ./Photos
filepilot undo ./Photos --apply
```

Repeat `--move` to select more copies in the same group. The default is a read-only
preview. Apply checks content again and moves only the selected copies to
`.filepilot-quarantine/`, preserving their relative paths. It rejects occupied
destinations, hard-link aliases, and linked paths. Use `history` to find a
specific run, then pass its ID to `undo --run`. Restore an original parent folder
before retrying undo if you removed it after quarantine. Use FilePilot 0.5.0 or
newer to read and undo quarantine history.

## Watch a folder

```bash
filepilot watch ./inbox                              # continuous preview
filepilot watch ./inbox --apply                      # organize stable files
filepilot watch ./inbox --apply --config rules.toml
filepilot watch ./inbox --interval 1 --settle 5 --json
```

The watcher runs in the foreground. Press **Ctrl+C** to stop it before using undo.
By default it polls once per second and waits for two seconds of unchanged
metadata. Files already in the folder also wait before being processed. A quiet
interval is a heuristic; keep temporary suffixes while writers are still working.

Previews are reported once per unchanged file. Applying watchers record each
batch in history and retry failed moves up to three times per observed version
of a file. Only one applying watcher can run for a folder. Rules are loaded at
startup; restart the watcher after editing them.

`--json` emits JSON Lines events. Use `--max-cycles N` for a bounded run. See
[watching details](docs/watching.md) for events, exit codes, and recovery behavior.

![Watching delayed files and undoing their moves](docs/watch-demo.gif)

Run the isolated demo with `python scripts/watch_demo.py`. It simulates a download,
checks that each file moves once, stops watching, and verifies undo. Regenerate
the GIF with `python scripts/watch_demo.py --gif docs/watch-demo.gif` after
installing the optional Pillow package. GIF export is not required to run FilePilot.

## Custom rules

```bash
filepilot init --output rules.toml
filepilot scan ./inbox --config rules.toml
filepilot organize ./inbox --config rules.toml --apply
```

`init` refuses to overwrite an existing file. A custom config **replaces** the
built-in rules. Unmatched files stay where they are. Save the TOML file as UTF-8
with or without a byte order mark. FilePilot excludes the selected config from
the organization plan.

```toml
[[rules]]
name = "Invoices"
extensions = ["pdf"]
contains = "invoice"
target = "Invoices/{year}/{month}"
rename = "{year}-{month}-{day}_{stem}{ext}"

[[rules]]
name = "Other documents"
extensions = ["pdf", "docx", "txt"]
target = "Documents"
```

Both extension and `contains` matching ignore case; when both are supplied,
both must match. Omit `extensions` or use `[]` to match any extension. Omit
`contains` to match any filename. Available template fields:

| Field | Value for `invoice.pdf` modified on 2026-11-08 |
| --- | --- |
| `{name}` | `invoice.pdf` |
| `{stem}` | `invoice` |
| `{ext}` | `.pdf` (includes the dot) |
| `{year}` / `{month}` / `{day}` | `2026` / `11` / `08` |

Dates use local time and modification time, not creation time or photo EXIF data.
Targets must be relative subdirectories using `/`. Rename templates must produce
a single filename. If `rename` is provided, include `{ext}` to keep the extension.
Unknown fields, path traversal, reserved Windows names, symbolic links, junctions,
and conflicting planned file/directory paths are rejected.

Built-in categories: Documents, Spreadsheets, Pictures, Videos, Audio, Archives.
Only immediate regular files are scanned; subdirectories, dotfiles, Windows hidden
files, links, and common incomplete-download suffixes are skipped.

## Scripting

```bash
filepilot scan ./inbox --json
filepilot organize ./inbox --apply --json
filepilot history ./inbox --json
filepilot undo ./inbox --json
filepilot duplicates ./inbox --json
```

Exit codes: `0` success or preview, `1` a run with failed/blocked entries,
`2` an input or filesystem error, `130` interruption. Read-only undo previews
return `0` even when some moves are blocked; inspect their per-file `status`.
Global filesystem/input errors go to stderr even with `--json`. Duplicate scans
include per-file failures in their JSON `errors` array and return `1` for a partial
report; a completed report, including one without duplicates, returns `0`.

## Safety and limits

Use a quiet folder. The lock coordinates FilePilot instances, not other apps
editing files or changing paths. Previews are regenerated by `organize --apply`,
so rescan after changing rules or folder contents, or use a saved plan to retain
the reviewed destinations. Undo checks content, not file identity or metadata.
It restores file paths, not previous edits.

Keep `.filepilot/` intact and do not relocate the organized root before undoing.
Interrupted runs can be inspected with `history` and recovered with `undo`.
Ambiguous states are left untouched for manual inspection. Journals use durable
file writes and atomic replacement, but there is no cross-filesystem transaction
or guarantee against power loss. Important files still need a separate backup.

On Windows, moves use non-replacing rename. On POSIX, moves use exclusive hard
links followed by unlink, so source and destination must share a filesystem that
supports hard links. Unsupported filesystems produce per-file errors; no copy
fallback is attempted. See [architecture and recovery](docs/architecture.md).

## Development

```bash
python -m pip install -e . -r requirements-dev.txt
python -m ruff check .
python -m ruff format --check .
python -m unittest discover -s tests -v
python -m coverage run -m unittest discover -s tests -v
python -m coverage combine
python -m coverage report
python -m build
```

To build the Windows x64 download in a dedicated Windows environment:

```powershell
py -3.13 -m venv .venv-build
.\.venv-build\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv-build\Scripts\python.exe scripts\build_windows.py
.\.venv-build\Scripts\python.exe scripts\verify_binary.py --bundle-dir dist\releases
```

CI runs the same binary checks. Tags in the form `vX.Y.Z` publish the tested
Windows artifact after the full quality matrix succeeds and the version and
checksums agree. [Release procedure](docs/windows-release.md).

Tests use real isolated files and subprocesses, including interrupted operations,
collisions, Unicode names, tampered journals, directory links, and process locks.
Filesystem scenarios are grouped into focused suites:

- `tests/test_organization.py`: rules, destination collisions, and file content.
- `tests/test_recovery.py`: undo, interrupted runs, and recoverable failures.
- `tests/test_native_filesystem.py`: native file handles, POSIX moves, and process locks.
- `tests/test_input_validation.py`: invalid configuration and journal data.

Run one suite with, for example:

```bash
python -m unittest discover -s tests -p test_recovery.py -v
```

The included CI workflow targets Windows and Ubuntu with Python 3.12 and 3.13.
Results are available in [GitHub Actions](https://github.com/amkumirab/FilePilot/actions).
See [the QA report](docs/qa-report.md) for measured coverage, tested failure
scenarios, and the limits of verification.

## Roadmap

- Scheduled runs and reports.
- Open saved plans and edit rules in the desktop app.

## License

[MIT](LICENSE).
