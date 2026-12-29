import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
LEGACY = ROOT / "archive" / "installed-1.0.0" / "skills"
INSTALLER = ROOT / "00_SETUP" / "install.py"
HOOK_REFERENCES = (
    "runtime/15-A.md",
    *(f"runtime/hooks/{number:02}.md" for number in range(1, 16)),
    *(f"runtime/hooks/events/{event}.md" for event in "ABCDEFGHIJKLM"),
)
USAGE_REFERENCES = (
    "runtime/08.md",
    "runtime/09.md",
    "runtime/hooks/events/F.md",
    "runtime/hooks/events/K.md",
)


def run_cli(script, *args, expected_status=0):
    result = subprocess.run(
        [sys.executable, str(script), *args], capture_output=True, text=True, encoding="utf-8"
    )
    assert result.returncode == expected_status, (script, args, result.stdout, result.stderr)
    return result.stdout


def verify_legacy_assets(skills):
    required_files = (
        "aapf-project-init/assets/originals/AAPF_v2_FULL.md",
        "aapf-project-init/assets/originals/aapf_materialize.py",
        "aapf-project-init/scripts/project.py",
        "aapf-project-init/templates/project/USAGE.md",
        "aapf-project-init/templates/AGENTS.md",
        "aapf-project-init/templates/CLAUDE.md",
        *(f"aapf-hooks/references/{path}" for path in HOOK_REFERENCES),
        *(f"aapf-usage/references/{path}" for path in USAGE_REFERENCES),
    )
    for path in required_files:
        assert (LEGACY / path).is_file(), f"Missing legacy snapshot file: {path}"

    for path in LEGACY.glob("aapf-*/**/*"):
        relative = path.relative_to(LEGACY)
        if path.is_file() and not (len(relative.parts) == 2 and path.name == "SKILL.md"):
            assert (skills / relative).read_bytes() == path.read_bytes(), relative

    for skill, references in (("aapf-hooks", HOOK_REFERENCES), ("aapf-usage", USAGE_REFERENCES)):
        index = (skills / skill / "references" / "INDEX.md").read_text(encoding="utf-8")
        for path in references:
            assert f"]({path})" in index, (skill, path)


def verify_roles(skills):
    roles = json.loads((ROOT / "templates" / "roles.json").read_bytes())
    assert set(roles["standard"]) == {"MAIN", "PROJECT-QA", "WIKI-AGENT"}, roles
    assert roles["aapfAdditional"] == ["CENTRAL-QA"], roles
    assert roles["dynamic"] == {"WORKER": {"parent": "MAIN"}}, roles
    assert roles["conditionalIndependent"]["TEST-QA"]["parent"] is None
    assert not roles["conditionalIndependent"]["TEST-QA"]["default_active"]
    assert (skills / "aapf-qa/verify.py").is_file()
    assert (skills / "aapf-execute/operations.py").is_file()
    assert roles["wikiRole"] == "Reader", roles
    assert roles["project_ready"] is False and roles["approved"] is False, roles

    for role in roles["standard"] + roles["aapfAdditional"] + list(roles["dynamic"]) + list(roles["conditionalIndependent"]):
        filename = f"{role}.md"
        expected = (ROOT / "agents" / filename).read_bytes()
        assert expected.startswith(f"# {role}\n".encode()), role
        assert (skills / "aapf-project-init" / "roles" / filename).read_bytes() == expected, role


def verify_project_lifecycle(project, skills):
    package = skills / "aapf-project-init"
    document_root = project / ".ops" / "aapf"
    manifest = document_root / "manifest.json"
    state = project / "STATE.md"
    usage = project / "USAGE.md"
    user_state = b"# Project state maintained by the user\n"
    user_usage = b"# Existing usage history\n\nSynthetic usage record for this test.\n"
    state.write_bytes(user_state)
    usage.write_bytes(user_usage)

    def run(mode, *options, expected_status=0):
        return json.loads(run_cli(
            package / "scripts" / "project.py", "--project", str(project), "--mode", mode,
            *options, expected_status=expected_status
        ))

    initial = run("status")
    assert initial["branch"] == "NEW" and initial["source_opened"] is False, initial
    assert not document_root.exists(), document_root

    materialized = run("materialize")
    assert materialized["branch"] == "FIRST_READ_REQUIRED", materialized
    assert materialized["state"] == "INITIALIZING", materialized
    assert materialized["current_step"] == "first_read", materialized
    assert materialized["full_source_consumed_at"] is None, materialized
    assert materialized["validation"]["verified"] is True, materialized["validation"]
    assert materialized["validation"]["hook_event_count"] == 13, materialized["validation"]
    assert (project / "TASKS.md").read_bytes() == (
        package / "templates" / "project" / "TASKS.md"
    ).read_bytes()

    full_source = (document_root / "archive" / "FULL.md").read_bytes()
    assert full_source == (package / "assets" / "originals" / "AAPF_v2_FULL.md").read_bytes()
    last_line = len(full_source.splitlines())
    partial_evidence = "Smoke fixture read through line 1"
    checkpoint = run("checkpoint-read", "--last-read-line", "1", "--evidence", partial_evidence)
    assert checkpoint["branch"] == "FIRST_READ_REQUIRED", checkpoint
    saved = checkpoint["read_checkpoint"]
    assert saved["last_read_line"] == 1 and saved["evidence"] == partial_evidence, saved
    assert saved["source_sha256"] == hashlib.sha256(full_source).hexdigest(), saved
    first_read_manifest = manifest.read_bytes()

    partial = run("status")
    assert partial["branch"] == "FIRST_READ_REQUIRED" and partial["read_checkpoint"] == saved, partial
    assert partial["full_source_consumed_at"] is None and partial["source_opened"] is False, partial
    run("mark-read", "--last-read-line", "1", "--evidence", partial_evidence, expected_status=2)
    assert manifest.read_bytes() == first_read_manifest

    complete_evidence = f"Smoke fixture read all {last_line} lines"
    completed = run("mark-read", "--last-read-line", str(last_line), "--evidence", complete_evidence)
    assert completed["branch"] == "RESUME", completed
    assert completed["full_source_consumed_at"] and completed["read_evidence"] == complete_evidence
    completed_manifest = manifest.read_bytes()

    resumed = run("status")
    assert resumed["branch"] == "RESUME" and resumed["source_opened"] is False, resumed
    assert resumed["current_step"] == "resume_from_saved_stage", resumed
    assert resumed["read_checkpoint"] == saved
    assert run("materialize")["branch"] == "RESUME"
    assert manifest.read_bytes() == completed_manifest
    assert run("verify")["verified"] is True
    for phase in (materialized, checkpoint, partial, completed, resumed):
        assert phase["project_ready"] is False and phase["automation_activated"] is False, phase
    assert state.read_bytes() == user_state and usage.read_bytes() == user_usage


def verify_install(project, provider, folder):
    def run(operation, expected_status=0):
        return run_cli(INSTALLER, operation, provider, "--project", str(project),
                       expected_status=expected_status)

    run("install")
    run("verify")
    run("install")
    skills = project / folder / "skills"
    assert len(list(skills.glob("aapf-*/SKILL.md"))) == 13
    report = "aapf-usage-report/SKILL.md"
    assert (skills / report).read_bytes() == (ROOT / "skills" / report).read_bytes()
    verify_legacy_assets(skills)
    verify_roles(skills)

    edited = skills / "aapf-central" / "SKILL.md"
    original = edited.read_bytes()
    edited.write_bytes(b"custom")
    for operation in ("check", "install", "update"):
        run(operation, expected_status=1)
        assert edited.read_bytes() == b"custom", operation
    edited.write_bytes(original)
    run("verify")
    verify_project_lifecycle(project, skills)


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        for provider, folder in (("codex", ".agents"), ("claude", ".claude")):
            project = Path(directory) / f"{provider} project"
            project.mkdir()
            verify_install(project, provider, folder)
    print("PASS dual-provider install, preserved legacy assets and roles, edit protection, first-read lifecycle")
