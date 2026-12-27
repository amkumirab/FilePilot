# Changelog

## Unreleased

### Added

- Select a custom TOML rules file from the desktop Organize tab and preview the
  new plan before moving files.

### Fixed

- Require full CLI option names so an abbreviated flag cannot trigger a move.
- Recheck source spelling and hard links before applying reviewed moves.
- Keep desktop restores tied to the reviewed history and ready paths.
- Keep history readable for distinct names such as `straße.pdf` and `strasse.pdf`.
  A new link in a restore path blocks that entry without hiding other runs.
- Accept Windows UTF-8 rules files with a byte order mark. Report malformed
  rules, ambiguous journals and unsupported polling intervals as input errors.
- Continue watching when an input disappears during planning.

## 0.7.0 - 2026-12-09

### Added

- The desktop Organize tab previews paths and rules, then verifies reviewed files
  and destinations before moving them. Organization history can restore a run.
- Desktop quarantine history lists runs by time, file count, and status.
- Select a run to preview its restore paths and blocked files before restoring.

## 0.6.0 - 2026-12-05

### Added

- Desktop duplicate review with folder selection, recursive scans, and file groups.
- Preview selected quarantine moves and restore the latest quarantine run from the window.
- Open the Windows desktop review by double-clicking FilePilot.exe or running `filepilot gui`.

## 0.5.0 - 2026-11-26

### Added
- Preview and quarantine explicitly selected duplicate copies with `--keep` and
  repeatable `--move` options. Apply verifies content and journals the original
  paths so that `undo` can restore copies to their original subfolders.
- Use `duplicates --recursive` to find matching files across subfolders.
  Reports use paths relative to the scan root and retain results when a subfolder
  cannot be read.

## 0.4.0 - 2026-11-17

### Added
- Read-only `duplicates FOLDER [--json]` reports of same-size, same-SHA-256 files.
- Size-first filtering and bounded streaming reads, with hard-link alias handling
  and logical duplicate byte totals.
- Per-file errors and exit 1 for partial reports; file identity/metadata checks
  during reading and again before reporting, plus root replacement detection.
- Source, subprocess, native file-sharing, and Windows executable verification
  for duplicate groups, changing files, read errors, and unchanged originals.

## 0.3.0 - 2026-11-16

### Added
- Save exact reviewed moves with `plan --output`, then validate or execute them
  using `apply`; previews remain read-only and execution requires `--apply`.
- Versioned JSON plans with source hashes, strict schema/path validation,
  exclusive creation, and bounded input size.
- Whole-batch checks under the folder lock before any saved-plan move. Changed
  sources or occupied destinations stop the batch without recording a run.
- Recheck saved hashes at each move and reuse normal history/undo for recovery.
- Source, CLI, and native Windows tests for saved plans and stale-batch refusal.

## 0.2.1 - 2026-11-11

### Added
- Standalone Windows x64 executable with an offline guide, sample rules,
  application and third-party licenses, version information, and build metadata.
- ZIP checksums and tests of the actual extracted executable with a minimal PATH.
- Automated tag releases that verify the source commit and downloaded draft
  assets before publication.

### Changed
- Extend CI with a Windows executable build and smoke tests.
- Expand verification to 128 tests, including release archive and version checks.

## 0.2.0 - 2026-11-10

### Added
- Foreground folder watching with configurable polling and settling intervals.
- Preview deduplication, bounded move retries, a single applying watcher per root,
  journaled batches, JSON Lines events, and graceful Ctrl+C shutdown.
- An isolated live watcher demo and animated README example.

### Changed
- Extend CI to exercise the installed watch command and subsequent undo.
- Expand verification to 113 tests, including native file sharing, stable-file
  tracking, duplicate suppression, retry limits, and interrupted watches.
- Measure line and branch coverage across CLI subprocesses in CI.
- Group filesystem tests into organization, recovery, native filesystem, and
  input validation suites.

### Fixed
- Normalize lock roots so relative paths and Windows short-path aliases work.
- Retry transient Windows journal access/sharing conflicts without replacing
  the previous journal on persistent failure.
- Explain unsupported file modification timestamps without a traceback.

## 0.1.0 - 2026-11-08

### Added
- Read-only previews and explicit application of file organization plans.
- Built-in file categories and ordered TOML rules with date/rename templates.
- Collision suffixes, source rechecks, path validation, and process locks.
- Per-run JSON journals, execution history, content-checked undo, and recovery
  of interrupted moves and restores.
- Machine-readable output, isolated demo, tests, and CI workflow.
