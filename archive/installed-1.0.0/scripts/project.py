#!/usr/bin/env python3
"""Prepare and inspect project-local AAPF documents with Python 3.9+."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import runpy

PACKAGE = Path(__file__).resolve().parents[1]
ORIGINALS = PACKAGE / "assets" / "originals"
TOOLS = runpy.run_path(str(ORIGINALS / "aapf_materialize.py"))
VERSION = TOOLS["VERSION"]
atomic = TOOLS["atomic"]
json_bytes = TOOLS["json_bytes"]
safe = TOOLS["safe"]
sha = TOOLS["sha"]
stamp = TOOLS["stamp"]
writer_lock = TOOLS["writer_lock"]

PROJECT_DOCS = (
    "STATE.md", "TASKS.md", "INTENT.md", "SPEC.md", "PLAN.md", "DECISIONS.md",
    "HANDOFF.md", "ARCHITECTURE.md", "SOURCES.md", "EVALUATION.md", "USAGE.md",
    "REVIEW.md", "SKILL_REGISTRY.md",
)
ROUTERS = ("AGENTS.md", "CLAUDE.md")


def inspect_manifest(output):
    path = safe(output, "manifest.json")
    if not path.exists():
        return None, False
    current = json.loads(path.read_bytes())
    if not isinstance(current, dict):
        raise ValueError("Invalid project manifest; recover the existing state before proceeding")
    if "framework_version" not in current or "schema_version" not in current:
        raise ValueError("Project manifest is missing version information; preserve and repair it")
    if current["framework_version"] != VERSION or current["schema_version"] != 1:
        return current, True
    return TOOLS["load"](output), False


def existing_root_docs(project):
    paths = {}
    for name in sorted(item.name for item in project.iterdir()):
        paths.setdefault(name.casefold(), []).append(name)
    return {
        name: paths[name.casefold()]
        for name in ROUTERS + PROJECT_DOCS
        if name.casefold() in paths
    }


def status(project, output, data, migration_required=False):
    result = {
        "project": str(project),
        "project_documents": existing_root_docs(project),
        "source_opened": False,
    }
    if data is None:
        return dict(result, branch="NEW", state="NEW", next="Start explicit project materialization.")
    result.update({
        "framework_version": data.get("framework_version"),
        "schema_version": data.get("schema_version"),
        "state": data.get("initialization_status"),
        "initialization_status": data.get("initialization_status"),
        "current_step": data.get("current_step"),
        "next_action": data.get("next_action"),
        "full_source_consumed_at": data.get("full_source_consumed_at"),
        "read_evidence": data.get("read_evidence"),
        "read_checkpoint": data.get("full_source_read_checkpoint"),
        "project_ready": data.get("project_ready"),
        "automation_activated": data.get("automation_activated"),
    })
    if migration_required:
        return dict(result, branch="MIGRATION_REQUIRED",
                    next="Review version differences and preserve existing first-read and project state.")
    result["missing"] = [
        path for path in data["files"] if not safe(output, path).is_file()
    ]
    if data["full_source_consumed_at"] is not None:
        return dict(result, branch="RESUME",
                    next="Follow START.md, STATE.md, TASKS.md and selected INDEX.md references.")
    return dict(result, branch="FIRST_READ_REQUIRED",
                next="Complete the actual first read from its checkpoint, then record evidence separately.")


def planned_files():
    reference_root = PACKAGE / "references"
    template_root = PACKAGE / "templates"
    mapping_bytes = safe(reference_root, "SOURCE_MAP.json").read_bytes()
    mapping = json.loads(mapping_bytes)
    full = safe(ORIGINALS, "AAPF_v2_FULL.md").read_bytes()
    if sha(full) != mapping["full_document_sha256"]:
        raise ValueError("Installed source archive differs from installed references")
    documents = {
        "archive/FULL.md": full,
        "SOURCE_MAP.json": mapping_bytes,
        "START.md": safe(reference_root, "START.md").read_bytes(),
        "INDEX.md": safe(reference_root, "INDEX.md").read_bytes(),
    }
    for group in ("chapters", "hook_subsections", "hook_events"):
        for item in mapping[group]:
            data = safe(reference_root, item["path"]).read_bytes()
            if sha(data) != item["sha256"]:
                raise ValueError(f"Installed reference differs from source map: {item['path']}")
            documents[item["path"]] = data
    root_docs = {name: safe(template_root, name).read_bytes() for name in ROUTERS}
    root_docs.update({
        name: safe(template_root, f"project/{name}").read_bytes() for name in PROJECT_DOCS
    })
    documents.update({f"templates/{name}": data for name, data in root_docs.items()})
    return documents, root_docs


def verify(output, data):
    result = TOOLS["verify"](output, data)
    result["source_opened"] = True
    try:
        mapping = json.loads(safe(output, "SOURCE_MAP.json").read_bytes())
        full = safe(output, "archive/FULL.md").read_bytes()
        original = TOOLS["extract_original"](full.decode("utf-8")).encode("utf-8")
        joined = b"".join(
            safe(output, item["path"]).read_bytes() for item in mapping["chapters"]
        )
        if sha(full) != mapping["full_document_sha256"] or joined != original:
            result["issues"].append({"issue": "stored archive and selected chapters differ"})
        if "hook_events" in mapping:
            events = mapping["hook_events"]
            event_source = safe(output, "runtime/hooks/05.md").read_bytes()
            rebuilt = b"".join(safe(output, item["path"]).read_bytes() for item in events)
            if [item["id"] for item in events] != ["15-A.5.header"] + [
                f"15-A.5.{event}" for event in "ABCDEFGHIJKLM"
            ] or rebuilt != event_source:
                result["issues"].append({"issue": "Hook events do not reconstruct section 15-A.5"})
            result["hook_event_count"] = len(events) - 1
    except (OSError, ValueError, KeyError, TypeError) as error:
        result["issues"].append({"issue": "could not verify stored references", "detail": str(error)})
    result["verified"] = not result["issues"]
    return result


def materialize(project, output):
    current, migration_required = inspect_manifest(output)
    if current is not None:
        return status(project, output, current, migration_required)
    with writer_lock(output):
        current, migration_required = inspect_manifest(output)
        if current is not None:
            return status(project, output, current, migration_required)
        documents, root_docs = planned_files()
        conflicts = []
        for name, content in documents.items():
            target = safe(output, name)
            if target.exists() and (not target.is_file() or target.read_bytes() != content):
                conflicts.append(name)
        if conflicts:
            raise ValueError("Existing AAPF documents differ; preserve them: " + ", ".join(conflicts))
        created = []
        for name, content in documents.items():
            target = safe(output, name)
            if not target.exists():
                atomic(target, content)
                created.append(f".ops/aapf/{name}")
        full = documents["archive/FULL.md"]
        data = {
            "schema_version": 1,
            "framework_version": VERSION,
            "created_at": stamp(),
            "initialization_status": "INITIALIZING",
            "document_materialization": "complete",
            "full_source_consumed_at": None,
            "read_evidence": None,
            "current_step": "first_read",
            "project_ready": False,
            "automation_activated": False,
            "full_source_line_count": len(full.splitlines()),
            "files": {name: {"sha256": sha(content)} for name, content in documents.items()},
        }
        validation = verify(output, data)
        if not validation["verified"]:
            raise ValueError("Project document verification failed: " + json.dumps(validation["issues"]))
        existing = existing_root_docs(project)
        for name, content in root_docs.items():
            if name in existing:
                continue
            try:
                atomic(safe(project, name), content)
            except FileExistsError:
                continue
            created.append(name)
        atomic(safe(output, "manifest.json"), json_bytes(data))
    result = status(project, output, data)
    return dict(result, created=created, validation=validation, source_opened=True)


def record_read(project, output, mode, evidence, last_read_line):
    current, migration_required = inspect_manifest(output)
    if current is None:
        raise ValueError("Materialize documentation before recording an actual read")
    if migration_required or current["full_source_consumed_at"] is not None:
        return status(project, output, current, migration_required)
    if not evidence or not evidence.strip():
        raise ValueError("Provide evidence of the actual source read")
    with writer_lock(output):
        current, migration_required = inspect_manifest(output)
        if current is None:
            raise ValueError("Project manifest disappeared during the operation")
        if migration_required or current["full_source_consumed_at"] is not None:
            return status(project, output, current, migration_required)
        full = safe(output, "archive/FULL.md").read_bytes()
        full_hash = sha(full)
        if full_hash != current["files"]["archive/FULL.md"]["sha256"]:
            raise ValueError("Stored archive changed; verify and recover it before recording a read")
        line_count = len(full.splitlines())
        checkpoint = current.get("full_source_read_checkpoint")
        if checkpoint is not None and (
            checkpoint["source_sha256"] != full_hash
            or not 0 < checkpoint["last_read_line"] <= line_count
        ):
            raise ValueError("Saved checkpoint differs from the preserved archive")
        if mode == "checkpoint-read":
            previous = checkpoint["last_read_line"] if checkpoint else 0
            if last_read_line is None or not previous < last_read_line <= line_count:
                raise ValueError("The checkpoint must advance to an existing source line")
            current["full_source_read_checkpoint"] = {
                "source_sha256": full_hash,
                "last_read_line": last_read_line,
                "evidence": evidence.strip(),
                "updated_at": stamp(),
            }
        else:
            if last_read_line is not None and last_read_line != line_count:
                raise ValueError("Complete the source through its last line before marking it read")
            current["full_source_consumed_at"] = stamp()
            current["read_evidence"] = evidence.strip()
            if current["current_step"] == "first_read":
                current["current_step"] = "resume_from_saved_stage"
        atomic(safe(output, "manifest.json"), json_bytes(current), replace=True)
    return dict(status(project, output, current), source_opened=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True, help="Existing project root directory")
    parser.add_argument("--mode", choices=("status", "materialize", "verify", "checkpoint-read", "mark-read"),
                        default="status")
    parser.add_argument("--evidence", help="Actual read evidence such as the session and last range")
    parser.add_argument("--last-read-line", type=int)
    args = parser.parse_args()
    project = args.project.expanduser().resolve(strict=True)
    if not project.is_dir():
        raise ValueError("Project path must be a directory")
    output = safe(project, ".ops/aapf")
    if args.mode == "materialize":
        result = materialize(project, output)
    elif args.mode in ("checkpoint-read", "mark-read"):
        result = record_read(project, output, args.mode, args.evidence, args.last_read_line)
    else:
        current, migration_required = inspect_manifest(output)
        if args.mode == "verify":
            if current is None or migration_required:
                raise ValueError("A supported project manifest is required to verify documents")
            result = verify(output, current)
        else:
            result = status(project, output, current, migration_required)
    print(json.dumps(result, indent=2))
    return 0 if result.get("verified", True) else 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(json.dumps({"error": str(error)}))
        raise SystemExit(2) from error
