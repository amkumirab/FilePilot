# FilePilot QA report

Windows x64, 2026-12-27. The source under test was `70f791f`, after the public
0.7.0 release. The package version still reads 0.7.0.

## Results

| Check | Result |
| --- | --- |
| CPython 3.12.10, editable install | 230 tests passed, 0 skipped |
| CPython 3.13.18, clean environment with the built wheel | 230 tests passed, 0 skipped |
| Desktop | 14 tests on Windows, including the confirmation dialog and both history views |
| Wheel demos | Organization and live monitoring restored all original bytes |
| Ruff 0.17.4 | Lint and formatting checks passed |
| Dependency audit | pip-audit reported no known vulnerabilities in the 7 build and 3 development pins |

Coverage.py 7.17.2 measured the 3.12 run, including CLI subprocesses. It recorded
1,455 of 1,502 statements (96.87%) and 441 of 474 branches (93.04%), for 95.95%
combined coverage. No lines were excluded. The audit covered the pinned packages
only. It did not assess the bundled interpreter or operating system.

### Compatibility with the public Windows download

The [0.7.0 ZIP](https://github.com/amkumirab/FilePilot/releases/tag/v0.7.0)
matched the published SHA-256 digest. The released executable organized files
and quarantined a nested copy in a disposable folder. The updated source listed
both runs and restored each by ID. The reverse check also passed. Both tests
compared original bytes and included a Persian filename.

### Regression checks

- The CLI rejects abbreviated options such as `--a` before creating a run.
  A disappearing input no longer stops later watch polls.
- UTF-8 rules files work with and without a byte order mark. Malformed rules and
  ambiguous JSON journals produce input errors.
- Distinct filenames that share a case-folded spelling survive an organization
  and undo cycle. A new junction blocks only its own restore path.
- Changing the spelling of a reviewed source or replacing a selected copy with
  a hard link stops the batch before the first move.
- A desktop restore rejects a changed journal. A path marked blocked in the
  preview stays put even if the obstruction disappears before confirmation.
- The Tk tests use temporary folders and supply the picker results. They exercise
  the actual Cancel and Move files buttons and verify the resulting files on disk.

## Tested behavior

| Area | Checks |
| --- | --- |
| Desktop | Folder and rules selection, resetting built-in rules, stale previews, confirmation, cancellation, separate histories, and selective restore |
| Quarantine | Keeper validation, independent copies, changed hashes, blocked destinations, nested restore, and retry |
| Preview | Read-only organization and undo; no state directory on empty/no-op runs |
| Rules | Every built-in extension, case-insensitive matching, ordered matches, custom TOML, catch-all, dates and renaming |
| Paths | Spaces and Persian filenames, traversal, reserved names, links/junctions, occupied target directories, planned file/directory conflicts |
| Collisions | Existing files and directories, planned duplicates, 96 inputs sharing one destination name and 8 preserved sentinel files |
| Content | Empty file, binary file larger than 16 MiB, byte-for-byte round trips and SHA-256 checks |
| Undo | Latest and explicit run IDs, repeated undo, occupied original paths, changed/missing files, destination replaced by a directory, blocked previews |
| Faults | Deleted sources, move permission errors, journal failures before/after moves, transient and persistent Windows sharing failures |
| Recovery | KeyboardInterrupt, real os._exit after moving, terminated lock-holder process, retry after failed undo, ambiguous hard-link state left untouched |
| Native behavior | Windows exclusive file handle blocks moves safely; POSIX open-file rename preserves the open handle's bytes; POSIX unlink rollback and cross-device failure |
| Inputs | Invalid TOML types/templates, malformed JSON/non-UTF-8 journals, duplicate entries, invalid hashes and out-of-root journal paths |
| CLI | All commands, help/version, JSON, human history, missing folders, invalid run IDs, exit codes 0/1/2/130 |
| Watching | Stable metadata, replaced identities, changes during planning, duplicate previews, retries, root removal/replacement, read-only mode, named locks, JSON Lines, bounded runs, and interruption |
| Release | Version/tag matching, archive contents, checksum changes, path traversal, symbolic links, clean-build provenance, source commit, notices, and missing resources |
| Saved plans | Versioned round trip, exclusive output, strict JSON/schema/type/hash checks, size limits, Unicode, duplicate/conflicting paths, case aliases, and junction/symlink rejection |
| Saved execution | Full preflight under lock, stale later entry prevents every move, metadata-preserving edits, exact recorded destinations, unchanged rules after saving, unrelated new files, late conflicts, interruption, and undo |
| Duplicates | Different names/extensions, same-size different bytes, empty files, size-first filtering, bounded chunk/total reads, hard links, missing identities, deterministic ordering, and skipped special files |
| Duplicate failures | Files changed during/after hashing, replacements, removed files, native Windows sharing denial, POSIX open handles, invalid root/listing, root replacement, partial JSON/exit 1, read-only Ctrl+C/exit 130, and closed reader handles |

## Defects reproduced and fixed

1. The initial remote run failed on Windows 3.12 and 3.13 because the lock helper
   compared a resolved candidate against an unresolved root. The helper now resolves
   roots before locking; a relative-root regression test covers the failure.
2. The dense-collision round trip exposed a Windows access/sharing error while
   replacing the journal. Relevant Windows errors are retried up to six times;
   persistent failure preserves the previous journal and stops execution.
3. Out-of-range timestamps could escape as raw date-conversion exceptions.
   These now produce a FilePilotError before any files are moved.
4. Duplicate scanner tests reproduced differing Windows `st_ctime_ns` values
   between path and handle queries on Python 3.12. The scanner now uses Windows
   birth time for identity metadata and retains POSIX change-time checks. A
   deterministic regression test covers the distinction, without relaxing size,
   file identity, modification-time, or content comparison.

## Limits

These checks cover the listed scenarios on the tested platforms. Power-loss
durability, arbitrary network shares, concurrent path replacement by other
processes, and restoration of edited content or ACLs are outside the tested scope.
Use a quiet directory and retain `.filepilot/` and independent backups. A crash
between POSIX link and unlink can leave both paths present. FilePilot preserves
both for manual inspection.

The local run covered Windows. Native POSIX locking and Linux filesystem
behavior were not exercised here. The [CI workflow](https://github.com/amkumirab/FilePilot/actions)
defines the Windows and Ubuntu matrix. Check the commit on each run before
using it as evidence for a particular build.
