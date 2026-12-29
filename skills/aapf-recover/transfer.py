"""Offline, explicit AAPF device handoff; never installs, activates or sends."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import unicodedata

DOCS = {"AGENTS.md", "CLAUDE.md", "INTENT.md", "SPEC.md", "PLAN.md", "STATE.md",
        "TASKS.md", "DECISIONS.md", "HANDOFF.md", "PRODUCT.md", "DESIGN.md",
        "SECURITY.md", "REVIEW.md", "USAGE.md", "ARCHITECTURE.md", "SOURCES.md", "EVALUATION.md", "SKILL_REGISTRY.md"}
DOC_KEYS = {name.casefold() for name in DOCS}
PROVIDERS = (".agents", ".claude")
PENDING = ".ops/aapf/device-transfer.pending.json"
POLICY = "policy.json"
HIST_POLICY = "policy.transfer.json"


def fail(message):
    raise ValueError(message)


def safe(path):
    """Check all existing ancestors before accessing a local path."""
    path = Path(os.path.abspath(path))
    for part in reversed((path, *path.parents)):
        if not os.path.lexists(part):
            continue
        st = part.lstat()
        if stat.S_ISLNK(st.st_mode) or getattr(part, "is_junction", lambda: False)():
            fail("Link/junction: " + str(part))
        if part != path and not stat.S_ISDIR(st.st_mode):
            fail("Non-directory ancestor: " + str(part))
        if not stat.S_ISDIR(st.st_mode) and (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1):
            fail("Unsafe file: " + str(part))
    return path


def file_hash(path):
    path = safe(path)
    if not path.is_file():
        fail("Missing regular file: " + str(path))
    h = hashlib.sha256()
    size = 0
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            size += len(block)
            h.update(block)
    return {"sha256": h.hexdigest(), "size": size}


def parts(name):
    if not isinstance(name, str) or not name:
        fail("Invalid relative path")
    p = name.split("/")
    for s in p:
        if (not s or s in (".", "..") or s[-1] in " ." or
                re.search(r'[\\:*?"<>|\x00-\x1f\x7f]', s) or
                re.fullmatch(r"(?i)(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?", s)):
            fail("Unsafe portable path: " + name)
    return p


def permitted(name):
    p = parts(name)
    for item in p:
        lower = item.casefold()
        if (lower in {".git", ".env", "credentials", "credentials.json", "id_rsa", "id_ed25519"}
                or lower.startswith(".env.") or lower.endswith((".pem", ".key", ".p12", ".pfx"))):
            fail("Credential/Git metadata must not be in a transfer bundle: " + name)
    if p[0] == "queue" and len(p) >= 2:
        return p[1] != HIST_POLICY
    if p[0] != "project":
        return False
    q = p[1:]
    if len(q) == 1:
        return q[0].casefold() in DOC_KEYS
    if q[:2] == [".ops", "aapf"]:
        return len(q) >= 3 and "/".join(q) != PENDING
    return (len(q) >= 2 and q[0] in PROVIDERS and
            (q[1:] == ["aapf.lock.json"] or
             len(q) >= 4 and q[1] == "skills" and q[2].startswith("aapf-")))


def check_names(names):
    seen = {}
    files = set(names)
    for name in names:
        if not permitted(name):
            fail("Unexpected payload path: " + name)
        p = parts(name)
        for i in range(1, len(p) + 1):
            prefix = "/".join(p[:i])
            normalized = unicodedata.normalize("NFD", prefix).casefold()
            if normalized in seen and seen[normalized] != prefix:
                fail("Case/Unicode alias: " + prefix)
            seen[normalized] = prefix
            if i < len(p) and prefix in files:
                fail("File/directory collision: " + prefix)


def walk(base):
    base = safe(base)
    if not base.exists():
        return
    if base.is_file():
        yield base
        return
    for entry in sorted(base.iterdir()):
        yield from walk(entry)


def git(project, *args):
    return subprocess.run(["git", "-c", "core.fsmonitor=false", "-C", str(project), *args], check=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, timeout=60, env=dict(os.environ, GIT_OPTIONAL_LOCKS="0")).stdout.strip()


def project_head(project):
    if not project.is_dir() or Path(git(project, "rev-parse", "--show-toplevel")) != project:
        fail("Use actual Git repository root")
    if git(project, "status", "--porcelain", "--untracked-files=normal"):
        fail("Commit/safely back up non-ignored changes first; project must be clean")
    return git(project, "rev-parse", "HEAD")


def private_json(path, value):
    path = safe(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as f:
        json.dump(value, f, sort_keys=True, indent=2, ensure_ascii=False)
        f.write("\n")


def copy_new(source, target, expected):
    source, target = safe(source), safe(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    safe(target)
    # Exclusive creation: do not overwrite existing data.
    with source.open("rb") as inp, target.open("xb") as out:
        for block in iter(lambda: inp.read(1024 * 1024), b""):
            out.write(block)
    if file_hash(target) != expected or file_hash(source) != expected:
        fail("Source changed or copy corrupted: " + str(source))


def unique_json(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            fail("Duplicate JSON key: " + k)
        obj[k] = v
    return obj


def source_walk(base):
    for f in walk(base):
        if "__pycache__" in f.parts or f.name == ".DS_Store" or f.suffix == ".pyc":
            continue
        yield f


def source_files(project, queue):
    if safe(project / PENDING).exists() or safe(queue / HIST_POLICY).exists():
        fail("Prior device transfer not finalized; review it before exporting")
    choices = sorted(p for p in project.iterdir() if p.name.casefold() in DOC_KEYS)
    choices.append(project / ".ops/aapf")
    for provider in PROVIDERS:
        choices.append(project / provider / "aapf.lock.json")
        folder = safe(project / provider / "skills")
        if folder.is_dir():
            choices.extend(sorted(folder.glob("aapf-*")))
    for choice in choices:
        for f in source_walk(choice):
            yield "project/" + f.relative_to(project).as_posix(), f
    for f in source_walk(queue):
        yield "queue/" + f.relative_to(queue).as_posix(), f


def assert_no_alias(target, root):
    path = target
    while path != root:
        parent = path.parent
        if parent.is_dir():
            canonical = unicodedata.normalize("NFD", path.name).casefold()
            for child in parent.iterdir():
                if (child.name != path.name and
                        unicodedata.normalize("NFD", child.name).casefold() == canonical):
                    fail("Existing case/Unicode alias: " + str(child))
        path = parent


def require_ignored(project, target):
    result = subprocess.run(["git", "-C", str(project), "check-ignore", "-q", "--",
                             target.relative_to(project).as_posix()], timeout=60, env=dict(os.environ, GIT_OPTIONAL_LOCKS="0"))
    if result.returncode != 0:
        fail("Local restore path is not ignored; review Git exclude rules first: " + str(target))


def overlap(a, b):
    return a == b or a in b.parents or b in a.parents


def destination(name, data, project, queue):
    p = parts(name)
    if p[0] == "queue":
        # Keep approval/policy byte-for-byte, but never recreate an enabled policy
        # on the destination host. Reviewer re-enables it only after revalidation.
        return queue / (HIST_POLICY if p[1:] == [POLICY] else "/".join(p[1:]))
    if p[1:] == [".ops", "aapf", "roles.local.json"]:
        return project / ".ops/aapf/device-transfer" / ("roles-" + data["sha256"] + ".json")
    return project.joinpath(*p[1:])


def validate(bundle, slug, head):
    manifest = safe(bundle / "manifest.json")
    data = json.loads(manifest.read_bytes(), object_pairs_hook=unique_json)
    if (not isinstance(data, dict) or set(data) != {"schema", "slug", "commit", "files"}
            or type(data["schema"]) is not int or data["schema"] != 1
            or data["slug"] != slug or data["commit"] != head
            or not isinstance(data["files"], dict)):
        fail("Bundle does not match project slug/commit/schema")
    files = data["files"]
    check_names(files)
    payload = safe(bundle / "payload")
    actual = {p.relative_to(payload).as_posix() for p in walk(payload)}
    if actual != set(files):
        fail("Payload inventory mismatch")
    if {p.name for p in bundle.iterdir()} != {"manifest.json", "payload"}:
        fail("Unexpected bundle contents")
    for name, expected in files.items():
        if (not isinstance(expected, dict) or set(expected) != {"sha256", "size"}
                or not isinstance(expected["sha256"], str)
                or not re.fullmatch("[0-9a-f]{64}", expected["sha256"])
                or type(expected["size"]) is not int or expected["size"] < 0
                or file_hash(payload / name) != expected):
            fail("Payload hash mismatch: " + name)
    return files


def transfer(args):
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", args.slug):
        fail("Invalid project slug")
    project, bundle, queue_root = map(safe, (args.project, args.bundle, args.queue_root))
    queue = safe(queue_root / args.slug)
    if any(overlap(a, b) for a, b in ((project,bundle),(queue_root,bundle),(project,queue_root))):
        fail("Project, queue and bundle must be disjoint")
    head = project_head(project)
    if args.action == "export":
        if bundle.exists():
            fail("Use a new, private bundle directory")
        sources = dict(source_files(project, queue))
        check_names(sources)
        manifest = {n: file_hash(p) for n, p in sources.items()}
        bundle.mkdir(mode=0o700)
        (bundle / "payload").mkdir()
        for name, source in sources.items():
            copy_new(source, bundle / "payload" / name, manifest[name])
        if project_head(project) != head or dict((n, file_hash(p)) for n,p in source_files(project,queue)) != manifest:
            fail("Source changed during export; keep source and retry to a new path")
        private_json(bundle / "manifest.json", dict(schema=1, slug=args.slug, commit=head, files=manifest))
        validate(bundle, args.slug, head)
        print("EXPORTED", len(manifest), "files; manifest SHA256", file_hash(bundle / "manifest.json")["sha256"])
        return
    files = validate(bundle, args.slug, head)
    if args.action == "verify":
        # Verify the received bundle itself without changing either project or queue.
        print("VERIFIED BUNDLE", len(files), "files; manifest SHA256", file_hash(bundle / "manifest.json")["sha256"])
        return
    # Map source paths, detect collisions and preflight all targets before writes.
    plan = {}
    for name, digest in files.items():
        target = safe(destination(name, digest, project, queue))
        assert_no_alias(target, project if project in target.parents else queue_root)
        if project in target.parents and not target.exists():
            require_ignored(project, target)
        key = unicodedata.normalize("NFD", str(target)).casefold()
        if key in plan:
            fail("Destination alias: " + name)
        if target.exists() and file_hash(target) != digest:
            fail("Conflict: " + str(target))
        plan[key] = (name, target, digest)
    marker = safe(project / PENDING)
    marker_data = dict(schema=1, slug=args.slug, commit=head, host_revalidation_required=True,
                       bundle_sha256=file_hash(bundle / "manifest.json")["sha256"])
    require_ignored(project, marker)
    assert_no_alias(marker, project)
    if safe(project / ".ops/aapf/roles.local.json").exists():
        fail("Destination roles already exist; review existing host role bindings first")
    if marker.exists() and json.loads(marker.read_bytes(), object_pairs_hook=unique_json) != marker_data:
        fail("Different transfer already pending")
    if safe(queue / POLICY).exists():
        fail("Destination has a live Wiki policy; stop sender and reconcile manually")
    # An independent target queue may contain additional receipts/cards: never
    # silently combine queues or reactivate a sender.
    expected_queue = {target for _, target, _ in plan.values() if queue in target.parents}
    if set(source_walk(queue)) - expected_queue:
        fail("Destination queue contains unrelated files; reconcile manually")
    # A marker precedes restored READY/history, including on partial failure.
    if not marker.exists():
        private_json(marker, marker_data)
    for name, target, digest in plan.values():
        if not target.exists():
            copy_new(bundle / "payload" / name, target, digest)
    if any(file_hash(t) != d for _, t, d in plan.values()) or project_head(project) != head:
        fail("Restored bytes/commit differ; keep source and retry after review")
    print("RESTORED", len(files), "files; host revalidation REQUIRED; no sender activated")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("export", "import", "verify"))
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--slug", required=True)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--queue-root", type=Path, default=Path.home()/".aapf/wiki")
    os.umask(0o077)
    try:
        transfer(parser.parse_args())
    except (ValueError, OSError, subprocess.SubprocessError, RecursionError) as exc:
        sys.exit("TRANSFER BLOCKED: " + str(exc))
