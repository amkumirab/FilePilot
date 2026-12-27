"""Plan reversible moves for explicitly selected duplicate copies."""

from pathlib import Path

from .engine import source_digest, validate_plan
from .paths import FilePilotError, independent_files, quarantine_target, root_directory
from .planner import Move, Plan


def plan_quarantine(
    folder: Path, keep: str, copies: list[str]
) -> tuple[Plan, Move, tuple[str, ...]]:
    root = root_directory(folder)
    if not copies:
        raise FilePilotError("Select at least one copy to quarantine.")
    files = independent_files(root, (keep, *copies))
    keeper, *moves = [
        Move(name, quarantine_target(name), "quarantine", info.st_size, info.st_mtime_ns)
        for name, info in files.items()
    ]
    if any(move.size != keeper.size for move in moves):
        raise FilePilotError("Selected copies must have the same content as the kept file.")
    plan = Plan(root, tuple(moves), ())
    digest = source_digest(root, keeper)
    hashes = (digest,) * len(moves)
    validate_plan(plan, hashes)
    return plan, keeper, hashes
