"""Validate the private CENTRAL-QA directories before granting filesystem access."""

from __future__ import annotations

import os
from pathlib import Path
import re
import stat
import sys

if os.name == "posix":
    import pwd


STATE_FILES = {
    "alerts.json", "host.stderr.log", "host.stdout.log", "metrics.json", "metrics.lock",
    "notifications.json", "notifications.lock", "reviews.json", "runner.lock", "runs.jsonl",
    "schedule.json", "sources.json",
}
ATOMIC_TEMP = re.compile(r"\.(aapf|sources)-[a-z0-9_]{8}")
METRICS_TEMP = re.compile(r"\.metrics-[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\.tmp")
REPORT = re.compile(r"(?:six-hour|research|daily|weekly|monthly)-[0-9]{8}T[0-9]{12}-[1-9][0-9]*\.json")
DARWIN_ALIASES = {Path("/tmp"): Path("/private/tmp"), Path("/var"): Path("/private/var"),
                  Path("/etc"): Path("/private/etc")}
SANDBOX_OWNER_HOME = "AAPF_CENTRAL_OWNER_HOME"


def canonical(path: Path) -> Path:
    path = Path(path)
    if not path.is_absolute() or ".." in path.parts:
        raise ValueError(f"Use an absolute CENTRAL-QA path without traversal: {path}")
    for part in (*reversed(path.parents), path):
        if not part.is_symlink():
            continue
        if sys.platform != "darwin" or part.resolve() != DARWIN_ALIASES.get(part):
            raise ValueError(f"CENTRAL-QA paths cannot traverse symlinks: {part}")
    return path.resolve()


def outside_project(path: Path) -> Path:
    """Return a canonical path that is outside any containing Git or AAPF project."""
    path = canonical(path)
    markers = (".git", ".ops/aapf", ".agents/aapf.lock.json", ".claude/aapf.lock.json")
    for directory in (path, *path.parents):
        if not directory.is_dir():
            continue
        if (any(os.path.lexists(directory / marker) for marker in markers)
                or ((directory / "HEAD").is_file() and (directory / "objects").is_dir()
                    and (directory / "refs").is_dir())
                or ((directory / "VERSION").is_file() and (directory / "00_SETUP/install.py").is_file())):
            raise ValueError(f"CENTRAL-QA paths must be outside Git and AAPF projects: {directory}")
    return path


def overlaps(first: Path, second: Path) -> bool:
    return first.is_relative_to(second) or second.is_relative_to(first)


def private_directory(path: Path, details: os.stat_result) -> None:
    if not stat.S_ISDIR(details.st_mode):
        raise ValueError(f"Expected a dedicated CENTRAL-QA directory: {path}")
    if os.name == "posix" and (details.st_uid != os.getuid() or details.st_mode & 0o077):
        raise ValueError(f"CENTRAL-QA directory must be private to its owner: {path}")


def private_file(path: Path, details: os.stat_result) -> None:
    if not stat.S_ISREG(details.st_mode) or details.st_nlink != 1:
        raise ValueError(f"Expected a regular CENTRAL-QA file without links: {path}")
    if os.name == "posix" and (details.st_uid != os.getuid() or details.st_mode & 0o022):
        raise ValueError(f"CENTRAL-QA file must be managed by its owner: {path}")


def inspect_state(state: Path) -> None:
    try:
        private_directory(state, state.lstat())
    except FileNotFoundError:
        return
    for entry in state.iterdir():
        try:
            details = entry.lstat()
        except FileNotFoundError:
            continue
        if entry.name == "reports":
            private_directory(entry, details)
            for report in entry.iterdir():
                if not (REPORT.fullmatch(report.name) or ATOMIC_TEMP.fullmatch(report.name)):
                    raise ValueError(f"Unexpected entry in CENTRAL-QA reports: {report}")
                try:
                    private_file(report, report.lstat())
                except FileNotFoundError:
                    continue
        elif (entry.name in STATE_FILES or ATOMIC_TEMP.fullmatch(entry.name)
              or METRICS_TEMP.fullmatch(entry.name)):
            private_file(entry, details)
        else:
            raise ValueError(f"Unexpected entry in CENTRAL-QA state: {entry}")


def owner_home() -> Path:
    if os.name != "posix":
        return Path.home().resolve()
    try:
        return Path(pwd.getpwuid(os.getuid()).pw_dir).resolve()
    except KeyError:
        # The macOS launcher resolves this before entering the sandbox, which denies directory services.
        home = Path(os.environ.get(SANDBOX_OWNER_HOME, ""))
        if sys.platform != "darwin" or not home.is_absolute() or ".." in home.parts:
            raise ValueError("Cannot resolve the CENTRAL-QA owner's home directory") from None
        return home


def validate_layout(state: Path, config: Path, drop: Path, repo: Path) -> tuple[Path, Path, Path]:
    """Validate and resolve scheduler paths without creating or changing any of them."""
    state, config, drop = (outside_project(path) for path in (state, config, drop))
    repo = Path(repo).resolve()
    if any(overlaps(path, repo) for path in (state, config, drop)):
        raise ValueError("CENTRAL-QA operational paths cannot overlap the AAPF source repository")
    if overlaps(state, config) or overlaps(state, drop) or overlaps(config, drop):
        raise ValueError("CENTRAL-QA state, config and metrics inbox must be separate")
    home = owner_home()
    if any(home.is_relative_to(path) for path in (state, drop)):
        raise ValueError("Use dedicated CENTRAL-QA state and metrics inbox directories")
    inspect_state(state)
    if drop.exists():
        private_directory(drop, drop.lstat())
    if config.exists():
        private_file(config, config.lstat())
    return state, config, drop
