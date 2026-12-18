#!/usr/bin/env python3
"""Install AAPF into local Agent Skills directories and verify the result."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent


def classify(source, target):
    if not os.path.lexists(target):
        return "missing"
    if target.is_symlink() and target.resolve() != source.resolve():
        return "conflict"
    if not target.is_dir():
        return "conflict"
    expected = {p.relative_to(source) for p in source.rglob("*")}
    actual = {p.relative_to(target) for p in target.rglob("*")}
    if expected != actual:
        return "conflict"
    for relative in expected:
        installed = target / relative
        packaged = source / relative
        if installed.is_symlink() or installed.is_file() != packaged.is_file():
            return "conflict"
        if packaged.is_file() and installed.read_bytes() != packaged.read_bytes():
            return "conflict"
    return "link" if target.is_symlink() else "copy"


def backup_conflicts(rows, parent):
    identifier = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    destination = parent / identifier
    for index, (target, _) in enumerate(rows):
        saved = destination / f"{index:02}" / target.name
        saved.parent.mkdir(parents=True, exist_ok=False)
        if target.is_symlink():
            (saved.parent / "link-target.txt").write_text(
                os.readlink(target) + "\n", encoding="utf-8")
        elif target.is_dir():
            shutil.copytree(target, saved, symlinks=True)
        else:
            shutil.copy2(target, saved)
        (saved.parent / "original-path.txt").write_text(str(target) + "\n", encoding="utf-8")
    return destination


def install_one(source, target, style):
    target.parent.mkdir(parents=True, exist_ok=True)
    if style == "link":
        target.symlink_to(source, target_is_directory=True)
    else:
        with tempfile.TemporaryDirectory(prefix=".aapf-install-", dir=target.parent.parent) as work:
            staged = Path(work) / target.name
            shutil.copytree(source, staged)
            if classify(source, staged) != "copy":
                raise ValueError(f"Staged bytes did not verify: {target}")
            current = classify(source, target)
            if current in {"copy", "link"}:
                return
            if current != "missing":
                raise ValueError(f"Skill path changed during installation: {target}")
            staged.rename(target)
    if classify(source, target) != style:
        raise ValueError(f"Installed bytes did not verify: {target}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("install", "verify"))
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--target", choices=("codex", "claude", "both"))
    target.add_argument("--skill-root", action="append", type=Path, help="Explicit skill root.")
    parser.add_argument("--style", choices=("copy", "link"), default="copy")
    parser.add_argument("--backup-dir", type=Path, default=Path.home() / ".aapf-skill-backups")
    args = parser.parse_args()
    try:
        verified = subprocess.run([sys.executable, str(ROOT / "scripts/release.py")],
                                  capture_output=True, text=True, encoding="utf-8", check=True)
        print(verified.stdout.splitlines()[0])
        home = Path.home()
        roots_by_agent = {
            "codex": home / ".agents" / "skills",
            "claude": Path(os.environ.get("CLAUDE_CONFIG_DIR") or home / ".claude") / "skills",
        }
        if args.skill_root:
            roots = args.skill_root
        elif args.target in (None, "both"):
            roots = roots_by_agent.values()
        else:
            roots = [roots_by_agent[args.target]]
        roots = sorted({path.expanduser().resolve() for path in roots})
        sources = sorted((ROOT / "skills").iterdir())
        rows = [(source, root / source.name) for source in sources for root in roots]
        conflicts = [(target, "conflict") for source, target in rows
                     if classify(source, target) == "conflict"]
        if conflicts and args.action == "install":
            backup = backup_conflicts(conflicts, args.backup_dir.expanduser().resolve())
            for target, _ in conflicts:
                print(f"CONFLICT {target}", file=sys.stderr)
            raise ValueError(f"Conflict backups recorded in {backup}; installation stopped")

        if args.action == "install":
            for source, target in rows:
                if classify(source, target) == "missing":
                    install_one(source, target, args.style)
        results = [{"skill": source.name, "path": str(target), "state": classify(source, target)}
                   for source, target in rows]
        print(json.dumps(results, ensure_ascii=False, indent=2))
        if any(row["state"] not in {"copy", "link"} for row in results):
            parser.exit(2, "Some skill directories are missing or differ from the package.\n")
    except subprocess.CalledProcessError as exc:
        parser.exit(2, f"Package verification failed:\n{exc.stderr}")
    except (OSError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    main()
