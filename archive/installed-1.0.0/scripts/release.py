#!/usr/bin/env python3
"""Build verified, self-contained Agent Skills from AAPF's shared references."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent.parent
FRAMEWORK_VERSION = "2.0.0"
PACKAGE_VERSION = "1.0.0"
ROUTES = {
    "aapf-project-init": ((), (), ()),
    "aapf-intent": ((4, 5, 17), (), ()),
    "aapf-execute": ((2, 4, 6, 8, 9, 11, 12, 13, 14, 17), (), ()),
    "aapf-usage": ((8, 9), (), ("F", "K")),
    "aapf-qa": ((2, 3, 7, 9, 11, 16), (12, 13), ()),
    "aapf-hooks": ((1, 12, 15), tuple(range(1, 16)), tuple("ABCDEFGHIJKLM")),
    "aapf-recover": ((1, 5, 10, 14), (), ("I", "J", "L", "M")),
    "aapf-skill-management": ((7, 12, 16), (), ()),
}
LOCAL_LINK = re.compile(r"\]\(([^()\s]+)\)")
SOURCE_ASSETS = (
    "AAPF_v2_FULL.md", "AAPF_v2_START_RESUME.md", "AAPF_v2_REFERENCE_BUNDLE.json",
    "AAPF_v2_VERIFICATION.md", "aapf_materialize.py",
)


def digest(path):
    with path.open("rb") as stream:
        sha = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(block)
        return sha.hexdigest()


def inventory(root):
    result = {}
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root).as_posix()
        if path.is_symlink():
            raise ValueError(f"Unexpected link in release: {relative}")
        if path.is_file():
            result[relative] = digest(path)
    return result


def write_generated(path, content):
    if path.is_symlink():
        raise ValueError(f"Unexpected link: {path}")
    if path.is_file():
        if path.read_bytes() != content:
            raise ValueError(f"Generated file differs; use a fresh release directory: {path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(content)


def selected_index(index, paths):
    rows = [line for line in index.splitlines()
            if any(link in paths for link in LOCAL_LINK.findall(line))]
    if not rows:
        raise ValueError("Reference scope is empty")
    return "\n".join([
        "# AAPF 원문 참조",
        "",
        "현재 작업에 해당하는 절을 선택한다. 초기화한 프로젝트에서는 프로젝트 목차를 먼저 사용한다.",
        "",
        "| 절 | 내용 | 파일 |",
        "|---|---|---|",
        *rows,
        "",
    ]).encode("utf-8")


def reference_payload(name):
    shared = ROOT / "references"
    if name == "aapf-project-init":
        files = {f"references/{path}": (shared / path).read_bytes()
                 for path in inventory(shared)}
        for path in inventory(ROOT / "templates"):
            files[f"templates/{path}"] = (ROOT / "templates" / path).read_bytes()
        files["scripts/project.py"] = (ROOT / "scripts/project.py").read_bytes()
        for path in ("AAPF_v2_FULL.md", "aapf_materialize.py"):
            relative = f"assets/originals/{path}"
            files[relative] = (ROOT / relative).read_bytes()
        return files
    chapters, hooks, events = ROUTES[name]
    paths = {f"runtime/{n:02}.md" for n in chapters}
    paths.update(f"runtime/hooks/{n:02}.md" for n in hooks)
    paths.update(f"runtime/hooks/events/{event}.md" for event in events)
    if name == "aapf-hooks":
        paths.add("runtime/15-A.md")
    files = {f"references/{path}": (shared / path).read_bytes() for path in paths}
    files["references/INDEX.md"] = selected_index(
        (shared / "INDEX.md").read_text(encoding="utf-8"), paths)
    if name == "aapf-hooks":
        files["references/COMPATIBILITY.md"] = (shared / "COMPATIBILITY.md").read_bytes()
    return files


def check_links(path):
    for link in LOCAL_LINK.findall(path.read_text(encoding="utf-8")):
        if "://" in link or link.startswith(("#", "mailto:")):
            continue
        target = (path.parent / link.split("#", 1)[0]).resolve()
        if ROOT not in target.parents or not target.exists():
            raise ValueError(f"Unresolved release link: {path.relative_to(ROOT)} → {link}")


def skill_manifest(build):
    skills = ROOT / "skills"
    if {path.name for path in skills.iterdir() if path.is_dir()} != set(ROUTES):
        raise ValueError("Expected exactly the eight AAPF skill folders")
    outputs = {}
    for name in ROUTES:
        folder = skills / name
        for relative, content in sorted(reference_payload(name).items()):
            target = folder / relative
            if build:
                write_generated(target, content)
            if not target.is_file() or target.read_bytes() != content:
                raise ValueError(f"Deployment mirror mismatch: {target.relative_to(ROOT)}")
        entrypoint = folder / "SKILL.md"
        head = entrypoint.read_text(encoding="utf-8").split("---", 2)
        if len(head) != 3 or head[0] or not re.search(rf"(?m)^name: {name}$", head[1]):
            raise ValueError(f"Unexpected skill name or frontmatter: {entrypoint}")
        check_links(entrypoint)
        check_links(folder / "references/INDEX.md")
        outputs[name] = {"entry_bytes": entrypoint.stat().st_size, "files": inventory(folder)}
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true", help="Create missing release artifacts.")
    args = parser.parse_args()
    try:
        for relative in ("README.md", "references/INDEX.md", "references/COMPATIBILITY.md"):
            check_links(ROOT / relative)
        manifest = {
            "package_schema_version": 1,
            "package_version": PACKAGE_VERSION,
            "framework_version": FRAMEWORK_VERSION,
            "originals": {f"assets/originals/{name}": digest(ROOT / "assets/originals" / name)
                          for name in SOURCE_ASSETS},
            "skills": skill_manifest(args.build),
        }
        blob = (json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
        if args.build:
            write_generated(ROOT / "manifest.json", blob)
        if (ROOT / "manifest.json").read_bytes() != blob:
            raise ValueError("Package manifest differs from sources or deployed mirrors")
        files = inventory(ROOT)
        files.pop("CHECKSUMS.sha256", None)
        checksums = "".join(f"{sha}  {path}\n" for path, sha in files.items()).encode()
        if args.build:
            write_generated(ROOT / "CHECKSUMS.sha256", checksums)
        if (ROOT / "CHECKSUMS.sha256").read_bytes() != checksums:
            raise ValueError("CHECKSUMS.sha256 differs from the release tree")
        print(f"Verified {len(manifest['skills'])} skills and {len(files)} files")
        for name, item in manifest['skills'].items():
            print(f"{name}: {item['entry_bytes']} bytes, {len(item['files'])} files")
    except (OSError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    main()
