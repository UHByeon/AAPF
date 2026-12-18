#!/usr/bin/env python3
"""Build or verify the lossless AAPF reference tree with Python 3.9+."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy

PACKAGE = Path(__file__).resolve().parents[1]
ORIGINALS = {
    "AAPF_v2_FULL.md": "ddf50621acb986a7ba19853028026ac44626d2f186b0bc7274269e31b01be1e5",
    "AAPF_v2_REFERENCE_BUNDLE.json": "ad4d95bab3e40af0a12cf37a5a49a4f705bef5e6237f8afc1de7a5bd87b85344",
    "AAPF_v2_START_RESUME.md": "620649c6a974f633440924a984e6e98720fff25e684a8960161eae56c459d0a1",
    "AAPF_v2_VERIFICATION.md": "862c080c6a9d2eda4e9863359aedc98a6b8f5ee989d294a68576f2f66d171918",
    "aapf_materialize.py": "19819af0b37bd40e5b452b31a2ed00fe3679d9c1c81751c4466d572fca79d7fa",
}
EVENT_IDS = list("ABCDEFGHIJKLM")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load_originals(attachments):
    originals = PACKAGE / "assets" / "originals"
    data = {}
    for name, expected in ORIGINALS.items():
        preserved = (originals / name).read_bytes()
        if digest(preserved) != expected:
            raise ValueError(f"Archived SHA-256 mismatch: {name}")
        if attachments is not None and (attachments / name).read_bytes() != preserved:
            raise ValueError(f"Attachment differs from archive: {name}")
        data[name] = preserved
    return data


def read_bundle(archive, materializer):
    bundle = json.loads(archive["AAPF_v2_REFERENCE_BUNDLE.json"])
    entries = {}
    for entry in bundle["files"]:
        path = entry["path"]
        materializer["safe"](PACKAGE, path)
        if entry["encoding"] != "utf-8" or path in entries:
            raise ValueError(f"Invalid or duplicate bundle entry: {path}")
        content = entry["content"].encode("utf-8")
        if digest(content) != entry["sha256"]:
            raise ValueError(f"Bundle SHA-256 mismatch: {path}")
        entries[path] = content
    if len(entries) != bundle["file_count"] or len(entries) != 45:
        raise ValueError("Reference bundle entry count mismatch")
    for path, entry in json.loads(entries["manifest.json"])["files"].items():
        if digest(entries[path]) != entry["sha256"]:
            raise ValueError(f"Bundle manifest SHA-256 mismatch: {path}")
    if entries["archive/FULL.md"] != archive["AAPF_v2_FULL.md"]:
        raise ValueError("Bundle archive does not match the original")
    return entries


def event_segments(subsection, heading_rows):
    rows = []
    for start, level, title in heading_rows(subsection):
        match = re.fullmatch(r"([A-M])\.\s+(.+)", title)
        if level == 3 and match is not None:
            rows.append((start, match.group(1), match.group(2)))
    if [event for _, event, _ in rows] != EVENT_IDS:
        raise ValueError("Expected A through M in the Hook event source")
    rows.insert(0, (0, "header", "Hook 이벤트 절 제목"))
    segments = []
    for index, (start, event, title) in enumerate(rows):
        end = rows[index + 1][0] if index + 1 < len(rows) else len(subsection)
        data = subsection[start:end].encode("utf-8")
        start_byte = len(subsection[:start].encode("utf-8"))
        filename = "00_header" if event == "header" else event
        segments.append({
            "id": f"15-A.5.{event}",
            "title": title,
            "path": f"runtime/hooks/events/{filename}.md",
            "start_byte": start_byte,
            "end_byte": start_byte + len(data),
            "sha256": digest(data),
            "data": data,
        })
    return segments


def derive(archive):
    materializer = runpy.run_path(str(PACKAGE / "assets" / "originals" / "aapf_materialize.py"))
    bundle = read_bundle(archive, materializer)
    full = archive["AAPF_v2_FULL.md"]
    original = materializer["extract_original"](full.decode("utf-8"))
    chapters = materializer["chapter_modules"](original)
    hook_chapter = next(item["content"] for item in chapters if item["id"] == "15-A")
    hooks = materializer["hook_modules"](hook_chapter)
    event_source = next(item["content"] for item in hooks if item["id"] == "15-A.5")
    events = event_segments(event_source, materializer["heading_rows"])
    files = {item["path"]: item["content"].encode("utf-8") for item in chapters + hooks}
    for path, content in files.items():
        if content != bundle[path]:
            raise ValueError(f"Bundle segment does not match source extraction: {path}")
    mapping = json.loads(bundle["SOURCE_MAP.json"])
    if mapping["original_sha256"] != digest(original.encode("utf-8")):
        raise ValueError("Bundle source map does not match the preserved block")
    if mapping["full_document_sha256"] != digest(full):
        raise ValueError("Bundle source map does not match the full source")
    expected_chapters = [
        {k: v for k, v in item.items() if k != "content"} for item in chapters
    ]
    expected_hooks = [{k: v for k, v in item.items() if k != "content"} for item in hooks]
    if mapping["chapters"] != expected_chapters or mapping["hook_subsections"] != expected_hooks:
        raise ValueError("Bundle source map does not match the extracted boundaries")
    mapping["hook_events"] = [
        {k: v for k, v in item.items() if k != "data"} for item in events
    ]
    mapping["hook_event_offsets_relative_to"] = "runtime/hooks/05.md"
    files.update({item["path"]: item["data"] for item in events})
    files["SOURCE_MAP.json"] = materializer["json_bytes"](mapping)
    index = [
        bundle["INDEX.md"].decode("utf-8").rstrip("\n"),
        "",
        "### 15-A.5 이벤트별 원문",
        "",
        "업무에 해당하는 이벤트 절만 열거나 전체 이벤트가 필요하면 15-A.5를 연다.",
        "",
        "| 절 | 내용 | 파일 |",
        "|---|---|---|",
    ]
    for item in events:
        path = item["path"]
        index.append(f'| {item["id"]} | {item["title"]} | [{path}]({path}) |')
    files["INDEX.md"] = ("\n".join(index) + "\n").encode("utf-8")
    files["START.md"] = bundle["START.md"] + (
        "\nHook 개별 이벤트 원문은 [INDEX.md](INDEX.md)의 15-A.5 이벤트 표에서 선택한다.\n"
        "이 표가 없는 이전 프로젝트는 INDEX의 15-A.5에서 해당 이벤트 제목을 찾는다.\n"
        "최초 읽기가 중간에 끊기면 manifest의 읽기 체크포인트에 마지막으로 읽은 행과 근거를 남긴다.\n"
    ).encode("utf-8")
    references = {f"references/{path}": data for path, data in files.items()}
    references["assets/ORIGINALS.sha256"] = "".join(
        f"{value}  originals/{name}\n" for name, value in sorted(ORIGINALS.items())
    ).encode("ascii")
    return references, mapping, bundle, materializer


def verify_reassembly(archive, mapping):
    full = archive["AAPF_v2_FULL.md"]
    first = b"<!-- AAPF_PRESERVED_ORIGINAL_BEGIN -->\n"
    last = b"<!-- AAPF_PRESERVED_ORIGINAL_END -->"
    if full.count(first) != 1 or full.count(last) != 1:
        raise ValueError("Preservation markers must occur exactly once")
    original = full.split(first, 1)[1].split(last, 1)[0]
    references = PACKAGE / "references"

    def join(key):
        return b"".join((references / item["path"]).read_bytes() for item in mapping[key])

    hook_chapter = (references / "runtime/15-A.md").read_bytes()
    event_section = (references / "runtime/hooks/05.md").read_bytes()
    if join("chapters") != original:
        raise ValueError("Chapter byte reconstruction does not match the preserved original")
    if join("hook_subsections") != hook_chapter:
        raise ValueError("Hook subsection byte reconstruction does not match 15-A")
    if join("hook_events") != event_section:
        raise ValueError("Event byte reconstruction does not match 15-A.5")
    return original, hook_chapter, event_section


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--originals", type=Path, help="Optionally compare each external attachment")
    parser.add_argument("--build", action="store_true", help="Create missing generated files without replacing any")
    args = parser.parse_args()
    archive = load_originals(args.originals)
    references, mapping, bundle, materializer = derive(archive)
    for relative, expected in references.items():
        target = materializer["safe"](PACKAGE, relative)
        if target.exists() and target.read_bytes() != expected:
            raise ValueError(f"Generated file differs from expected content: {relative}")
        if not args.build and not target.is_file():
            raise FileNotFoundError(relative)
    if args.build:
        for relative, expected in references.items():
            target = materializer["safe"](PACKAGE, relative)
            if not target.exists():
                materializer["atomic"](target, expected)
    original, hook, events = verify_reassembly(archive, mapping)
    print(json.dumps({
        "verified": True,
        "attachments_compared": args.originals is not None,
        "originals": {
            name: {"sha256": digest(data), "bytes": len(data)} for name, data in archive.items()
        },
        "full_document_lines": len(archive["AAPF_v2_FULL.md"].splitlines()),
        "bundle_files_verified": len(bundle),
        "reference_files_verified": len(references) - 1,
        "chapter_count": len(mapping["chapters"]),
        "preserved_original_bytes": len(original),
        "hook_subsection_count": len(mapping["hook_subsections"]) - 1,
        "hook_chapter_bytes": len(hook),
        "hook_event_count": len(mapping["hook_events"]) - 1,
        "hook_event_section_bytes": len(events),
    }, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise SystemExit(str(error)) from error
