#!/usr/bin/env python3
"""Losslessly split the supplied AAPF document into reference files.

This utility only creates documentation and its index/state. It never changes
host configuration, installs skills, registers hooks/schedules, or starts agents.
Python 3.9+; standard library only.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile

VERSION = "2.0.0"
BEGIN = "<!-- AAPF_PRESERVED_ORIGINAL_BEGIN -->\n"
END = "<!-- AAPF_PRESERVED_ORIGINAL_END -->"
MANIFEST = "manifest.json"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def check_path(path):
    for item in [path, *path.parents]:
        if item.is_symlink() or getattr(item, "is_junction", lambda: False)():
            raise ValueError("Linked output paths are not supported: " + str(item))
        try:
            attrs = getattr(item.lstat(), "st_file_attributes", 0)
        except FileNotFoundError:
            attrs = 0
        if attrs & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400):
            raise ValueError("Reparse output paths are not supported: " + str(item))


def safe(root, relative):
    if not isinstance(relative, str) or "\\" in relative or ":" in relative:
        raise ValueError("Invalid relative path")
    p = Path(relative)
    if p.is_absolute() or ".." in p.parts or not p.parts:
        raise ValueError("Unsafe relative path")
    target = root / p
    check_path(target)
    return target


def atomic(path, data, replace=False):
    check_path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    check_path(path)
    fd, tmp = tempfile.mkstemp(prefix=".aapf-", dir=str(path.parent))
    tmp = Path(tmp)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if replace:
            os.replace(tmp, path)
        elif os.name == "nt":
            os.rename(tmp, path)
        else:
            os.link(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


@contextmanager
def writer_lock(root):
    """Coordinate instances of this utility; not a hostile-filesystem sandbox."""
    check_path(root)
    root.mkdir(parents=True, exist_ok=True)
    check_path(root)
    lock = safe(root, ".document-writer.lock")
    fd = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(json.dumps({"pid":os.getpid(), "started_at":stamp()}))
        yield
    finally:
        if lock.is_file() and not lock.is_symlink():
            lock.unlink()


def heading_rows(text):
    """Return headings outside fenced code, with exact character positions."""
    pos, fence = 0, None
    rows = []
    for line in text.splitlines(keepends=True):
        marker = re.match(r"^\s*(`{3,}|~{3,})", line)
        if marker:
            token = marker.group(1)
            if fence is None:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence):
                fence = None
        elif fence is None:
            h = re.match(r"^(#{1,6})\s+(.+?)\s*$", line)
            if h:
                rows.append((pos, len(h.group(1)), h.group(2)))
        pos += len(line)
    return rows


def extract_original(document):
    if document.count(BEGIN) != 1 or document.count(END) != 1:
        raise ValueError("Expected exactly one preserved-original block in the full document")
    a = document.index(BEGIN) + len(BEGIN)
    b = document.index(END, a)
    return document[a:b]


def chapter_modules(original):
    rows = []
    for pos, level, title in heading_rows(original):
        match = re.match(r"^(\d+|15-A)\.\s+(.+)$", title)
        if match and level <= 2:
            rows.append((pos, match.group(1), match.group(2)))
    expected = [str(n) for n in range(16)] + ["15-A"] + [str(n) for n in range(16, 21)]
    if [row[1] for row in rows] != expected:
        raise ValueError("Original chapter sequence is missing, duplicated, or out of order")
    modules = []
    for i, (pos, key, title) in enumerate(rows):
        start = 0 if i == 0 else pos
        end = rows[i + 1][0] if i + 1 < len(rows) else len(original)
        filename = "runtime/" + (key.zfill(2) if key.isdigit() else key) + ".md"
        content = original[start:end]
        modules.append({"id": key, "title": title, "path": filename,
                        "start_character": start, "end_character": end,
                        "sha256": sha(content.encode("utf-8")), "content": content})
    if "".join(m["content"] for m in modules) != original:
        raise ValueError("Lossless source reconstruction failed")
    return modules


def hook_modules(chapter):
    rows = [(p, m.group(1), m.group(2)) for p, level, title in heading_rows(chapter)
            if (m := re.match(r"^15-A\.(\d+)\.\s+(.+)$", title))]
    if [r[1] for r in rows] != [str(n) for n in range(1, 16)]:
        raise ValueError("Expected all fifteen Hook subsections")
    pieces = [{"id": "15-A.header", "title": "Hook chapter heading", "path": "runtime/hooks/00_header.md",
               "content": chapter[:rows[0][0]]}]
    for i, (start, key, title) in enumerate(rows):
        end = rows[i + 1][0] if i + 1 < len(rows) else len(chapter)
        pieces.append({"id": "15-A."+key, "title": title,
                       "path": "runtime/hooks/"+key.zfill(2)+".md", "content": chapter[start:end]})
    for item in pieces:
        item["sha256"] = sha(item["content"].encode("utf-8"))
    if "".join(p["content"] for p in pieces) != chapter:
        raise ValueError("Lossless Hook reconstruction failed")
    return pieces


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2)+"\n").encode("utf-8")


def load(root):
    p = safe(root, MANIFEST)
    if not p.exists():
        return None
    data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema_version") != 1 or not isinstance(data.get("files"), dict):
        raise ValueError("Invalid manifest; preserve and review it rather than overwriting")
    required_fields = ["framework_version", "initialization_status", "document_materialization", "current_step", "created_at"]
    if any(not isinstance(data.get(k),str) or not data[k].strip() for k in required_fields):
        raise ValueError("Manifest is missing required state metadata; preserve and repair it")
    if data["framework_version"] != VERSION:
        raise ValueError("Framework version differs; review migration before reuse")
    if any(not isinstance(data.get(k),bool) for k in ["project_ready", "automation_activated"]):
        raise ValueError("Manifest is missing explicit readiness/activation flags")
    if "full_source_consumed_at" not in data or "read_evidence" not in data:
        raise ValueError("Manifest is missing first-read metadata")
    for key in ["full_source_consumed_at", "read_evidence"]:
        if data[key] is not None and (not isinstance(data[key],str) or not data[key].strip()):
            raise ValueError("Invalid first-read metadata: " + key)
    if (data["full_source_consumed_at"] is None) != (data["read_evidence"] is None):
        raise ValueError("First-read time and evidence must be recorded together")
    required_paths = ["archive/FULL.md", "SOURCE_MAP.json", "INDEX.md", "START.md",
                      "templates/AGENTS.md", "templates/CLAUDE.md"]
    required_paths += ["runtime/"+str(n).zfill(2)+".md" for n in range(21)] + ["runtime/15-A.md"]
    required_paths += ["runtime/hooks/00_header.md"] + ["runtime/hooks/"+str(n).zfill(2)+".md" for n in range(1,16)]
    if any(name not in data["files"] for name in required_paths):
        raise ValueError("Manifest is missing required document entries; preserve and repair it")
    for path, info in data["files"].items():
        safe(root, path)
        if not isinstance(info,dict) or not isinstance(info.get("sha256"),str) or not re.fullmatch(r"[0-9a-f]{64}",info["sha256"]):
            raise ValueError("Invalid file hash entry: " + path)
    return data


def status(root, data):
    if data is None:
        return {"state": "NEW", "next": "Materialize the supplied full document; no project automation is active."}
    missing = [p for p in data["files"] if not safe(root, p).is_file()]
    return {"state": data.get("initialization_status"), "full_source_consumed_at": data.get("full_source_consumed_at"),
            "missing": missing, "source_reloaded": False, "automation_activated": False,
            "next": "Read START.md, current project state and only the selected runtime section. Do not reload the full source."
                    if data.get("full_source_consumed_at") else "The agent must read the full source once and record that actual read. File creation alone is not a read."}


def verify(root, data):
    issues = []
    for name, info in data["files"].items():
        p = safe(root, name)
        if not p.is_file():
            issues.append({"path": name, "issue": "missing"})
        elif sha(p.read_bytes()) != info["sha256"]:
            issues.append({"path": name, "issue": "changed; review before treating as an exact source extract"})
    chapter_count = hook_count = None
    try:
        mapping = json.loads(safe(root, "SOURCE_MAP.json").read_text(encoding="utf-8"))
        chapter_count = len(mapping["chapters"])
        hook_count = len(mapping["hook_subsections"])-1
        joined = b"".join(safe(root, m["path"]).read_bytes() for m in mapping["chapters"])
        if sha(joined) != mapping["original_sha256"]:
            issues.append({"issue": "chapter reconstruction does not match the original"})
        hook_joined = b"".join(safe(root, m["path"]).read_bytes() for m in mapping["hook_subsections"])
        hook = next((m for m in mapping["chapters"] if m["id"] == "15-A"), None)
        if hook is None:
            issues.append({"issue": "source map is missing chapter 15-A"})
        elif sha(hook_joined) != hook["sha256"]:
            issues.append({"issue": "Hook subsection reconstruction does not match chapter 15-A"})
    except (OSError, ValueError, KeyError, TypeError) as exc:
        issues.append({"issue": "cannot reconstruct source", "detail": str(exc)})
    return {"verified": not issues, "chapter_count": chapter_count,
            "hook_subsection_count": hook_count, "issues": issues}


def materialize(root, source):
    existing = load(root)
    if existing is not None:
        return status(root, existing)
    text = source.read_text(encoding="utf-8")
    original = extract_original(text)
    modules = chapter_modules(original)
    hooks = hook_modules(next(m["content"] for m in modules if m["id"] == "15-A"))
    extracts = modules + hooks
    mapping = {"schema_version": 1, "framework_version": VERSION, "original_sha256": sha(original.encode()),
               "full_document_sha256": sha(text.encode()),
               "chapters": [{k:v for k,v in m.items() if k != "content"} for m in modules],
               "hook_subsections": [{k:v for k,v in m.items() if k != "content"} for m in hooks]}
    index = ["# AAPF 원문 참조 목차", "", "먼저 manifest.json과 현재 STATE/TASKS를 확인한다. 전체 원문은 최초 1회 이후 다시 읽지 않는다.", "",
             "이 파일들은 요약본이 아니라 원문의 해당 구간을 그대로 추출한 것이다.", "", "| 절 | 내용 | 파일 |", "|---|---|---|"]
    for m in modules:
        index.append(f'| {m["id"]} | {m["title"]} | [{m["path"]}]({m["path"]}) |')
    index += ["", "Hook의 일부 작업만 필요하면 runtime/hooks/의 해당 절을 선택한다.", "", "| 절 | 내용 | 파일 |", "|---|---|---|"]
    for m in hooks[1:]:
        index.append(f'| {m["id"]} | {m["title"]} | [{m["path"]}]({m["path"]}) |')
    start = """# AAPF 최초 진입/재개

1. manifest.json의 full_source_consumed_at과 initialization_status를 먼저 확인한다.
2. 아직 원문을 읽지 않았으면 archive/FULL.md를 처음 한 번 읽고 실제 읽기 완료를 기록한다.
3. 한 번 읽었다면 INITIALIZING이나 AWAITING_INTENT여도 전체 원문을 다시 읽지 않는다.
4. INDEX.md에서 현재 작업에 해당하는 원문 추출 파일만 선택하고 프로젝트의 STATE/TASKS/INTENT와 함께 읽는다.
5. 초기 읽기 완료와 초기화 READY는 별개다. 실제 승인·기능 검증 전에는 READY를 표시하지 않는다.
6. 파일 누락·버전 차이는 영향받는 절만 복구·비교한다. 기존 사용자 파일을 덮어쓰지 않는다.
7. 이 문서 도구는 파일만 생성한다. 설정·외부 스킬·Hook·스케줄·에이전트를 활성화하지 않는다.

일반 업무: 4/6/17장 중 필요한 범위. 사용량: 8/9장. QA 정기 검토: 7/16장.
Hook: 15-A의 해당 하위절. 압축·복구: 10장. 품질: 11장. 최초 설치 절차 전체 재실행은 하지 않는다.

INTENT.md, SPEC.md, PLAN.md, STATE.md, TASKS.md, DECISIONS.md, HANDOFF.md 등의 실제 프로젝트 문서는
관련 원문 규칙에 따라 작업하면서 작성·갱신한다. 초기화 중단 위치와 다음 행동은 STATE.md와 manifest에 남긴다.
파일 분할과 읽기 완료는 프로젝트 초기화 완료를 뜻하지 않는다. 문서 도구는 한 번에 한 프로세스만 실행한다.
"""
    router = """# AAPF 문서 라우터 제안

- 프로젝트 .ops/aapf/manifest.json과 현재 STATE.md, 활성 TASKS만 먼저 확인한다.
- full_source_consumed_at이 있으면 긴 최초 프롬프트·보관본을 다시 읽지 않는다.
- .ops/aapf/INDEX.md에서 해당 업무의 원문 추출 문서만 읽는다.
- 새 실질적 업무의 grill-me 사용/생략 선택을 확인하되, 이미 선택한 답변과 후속 대화에는 반복 질문하지 않는다.
- 작업 종료 시 실제 검증·상태·사용량과 모델/추론별 추정 또는 추정 보류를 보고한다.
- 기존 지침과 실제 권한을 보존한다. 문서가 있다는 사실을 기능 활성화로 간주하지 않는다.

이 파일은 기존 AGENTS.md/CLAUDE.md에 검토 후 병합하는 제안이다. 원문 전체를 붙이지 않는다.
"""
    files = {m["path"]:m["content"].encode("utf-8") for m in extracts}
    files.update({"archive/FULL.md":text.encode(), "SOURCE_MAP.json":json_bytes(mapping),
                  "INDEX.md":("\n".join(index)+"\n").encode(), "START.md":start.encode(),
                  "templates/AGENTS.md":router.encode(), "templates/CLAUDE.md":router.encode()})
    conflicts = []
    for name, content in files.items():
        p = safe(root, name)
        if p.exists() and (not p.is_file() or p.read_bytes() != content):
            conflicts.append(name)
    if conflicts:
        raise ValueError("Existing files differ; nothing was overwritten: " + ", ".join(conflicts))
    changed = []
    for name, content in files.items():
        p = safe(root, name)
        if not p.exists():
            atomic(p, content)
            changed.append(name)
        elif not p.is_file() or p.read_bytes() != content:
            raise ValueError("Existing file changed during creation; it was preserved: " + name)
    data = {"schema_version":1, "framework_version":VERSION, "created_at":stamp(),
            "initialization_status":"INITIALIZING", "document_materialization":"complete",
            "full_source_consumed_at":None, "read_evidence":None, "current_step":"first_read",
            "project_ready":False, "automation_activated":False,
            "files":{name:{"sha256":sha(content)} for name,content in files.items()}}
    validation = verify(root, data)
    if not validation["verified"]:
        raise ValueError("Document verification failed; initialization was not marked complete: " + json.dumps(validation,ensure_ascii=False))
    atomic(safe(root, MANIFEST),json_bytes(data))
    return {"document_files_created":len(changed), "initialization_status":"INITIALIZING",
            "full_source_consumed_at":None, "automation_activated":False,
            "validation":validation, "next":"Read START.md. Record actual first read separately from project readiness."}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",required=True,help="Document directory, usually PROJECT/.ops/aapf")
    p.add_argument("--source",help="Full original AAPF v2 Markdown; needed for initial materialize only")
    p.add_argument("--mode",choices=["materialize","status","verify","mark-read"],default="materialize")
    p.add_argument("--evidence",help="Actual first-read message/event reference; required for mark-read")
    args=p.parse_args()
    root=Path(os.path.abspath(os.path.expanduser(args.output)))
    check_path(root)
    data=load(root)
    if args.mode=="status":
        result=status(root,data)
    elif args.mode=="verify":
        if data is None:raise ValueError("No manifest")
        result=verify(root,data)
    elif args.mode=="mark-read":
        if data is None or not args.evidence or not args.evidence.strip():raise ValueError("Require an existing manifest and actual read evidence")
        with writer_lock(root):
            data=load(root)
            if data is None:raise ValueError("Manifest disappeared during the operation")
            if not data.get("full_source_consumed_at"):
                data["full_source_consumed_at"]=stamp()
                data["read_evidence"]=args.evidence.strip()
                if data.get("current_step")=="first_read":
                    data["current_step"]="resume_from_saved_stage"
                atomic(safe(root,MANIFEST),json_bytes(data),replace=True)
        result=status(root,data)
    elif data is not None:
        result=status(root,data)
    else:
        if not args.source:raise ValueError("Provide --source on first materialization")
        with writer_lock(root):
            result=materialize(root,Path(args.source))
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0 if result.get("verified",True) and result.get("validation",{}).get("verified",True) else 2


if __name__=="__main__":
    try:
        raise SystemExit(main())
    except (OSError,ValueError,KeyError,TypeError) as exc:
        print(json.dumps({"error":str(exc),"existing_files_preserved":True},ensure_ascii=False))
        raise SystemExit(2)
