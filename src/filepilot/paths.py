"""Constrain all file operations to the selected directory."""

import os
import stat
from pathlib import Path

QUARANTINE_DIRECTORY = ".filepilot-quarantine"


def quarantine_target(source: str) -> str:
    validate_relative(source)
    if source.split("/")[0].casefold() == QUARANTINE_DIRECTORY:
        raise FilePilotError("Select a file outside the quarantine directory.")
    return f"{QUARANTINE_DIRECTORY}/{source}"


class FilePilotError(Exception):
    """A readable configuration or operation error."""


def root_directory(path: Path) -> Path:
    root = path.expanduser().resolve(strict=True)
    if not root.is_dir():
        raise FilePilotError(f"Not a directory: {root}")
    return root


def is_link(path: Path) -> bool:
    return path.is_symlink() or path.is_junction()


def is_hidden(path: Path) -> bool:
    return path.name.startswith(".") or bool(
        getattr(path.stat(follow_symlinks=False), "st_file_attributes", 0)
        & stat.FILE_ATTRIBUTE_HIDDEN
    )


def validate_relative(value: str, *, internal: bool = False) -> None:
    if not isinstance(value, str) or not value or "\\" in value:
        raise FilePilotError(f"Expected a relative path with forward slashes: {value!r}")
    parts = value.split("/")
    reserved = {"CON", "PRN", "AUX", "NUL"} | {
        f"{prefix}{number}" for prefix in ("COM", "LPT") for number in range(1, 10)
    }
    for part in parts:
        if (
            part in ("", ".", "..")
            or part.endswith((" ", "."))
            or any(ord(char) < 32 or char in '<>:"|?*' for char in part)
            or part.split(".")[0].upper() in reserved
        ):
            raise FilePilotError(f"Unsafe or non-portable path: {value!r}")
        if part.casefold() == ".filepilot" and not internal:
            raise FilePilotError("The .filepilot directory is reserved for history.")


def safe_path(root: Path, relative: str, *, internal: bool = False) -> Path:
    validate_relative(relative, internal=internal)
    candidate = root
    for part in relative.split("/"):
        candidate = candidate / part
        if is_link(candidate):
            raise FilePilotError(f"Symbolic links and junctions are not followed: {candidate}")
    if not candidate.resolve().is_relative_to(root):
        raise FilePilotError(f"Path escapes the selected folder: {relative}")
    return candidate


def exact_source(root: Path, relative: str) -> Path:
    path = safe_path(root, relative)
    if path.resolve(strict=True).relative_to(root).as_posix() != relative:
        raise FilePilotError(f"Use the exact relative path reported for this file: {relative}")
    return path


def independent_files(root: Path, names: tuple[str, ...]) -> dict[str, os.stat_result]:
    """Check that the keeper and copies are separate, exactly named regular files."""
    if len({name.casefold() for name in names}) != len(names):
        raise FilePilotError("Select distinct paths for the kept file and each copy.")
    identities = set()
    files = {}
    for relative in names:
        path = exact_source(root, relative)
        info = path.stat(follow_symlinks=False)
        if not stat.S_ISREG(info.st_mode):
            raise FilePilotError(f"Not a regular file: {relative}")
        identity = info.st_dev, info.st_ino
        if info.st_ino and identity in identities:
            raise FilePilotError(f"Hard-link aliases are not independent copies: {relative}")
        identities.add(identity)
        files[relative] = info
    return files
