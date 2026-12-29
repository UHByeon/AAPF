"""Install and inspect a local launchd timer for the bounded CENTRAL-QA runner."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import signal
import stat
import subprocess
import sys
import sysconfig
from tempfile import NamedTemporaryFile

if os.name == "posix":
    import pwd

if __package__:
    from .paths import SANDBOX_OWNER_HOME, outside_project, validate_layout
else:
    from paths import SANDBOX_OWNER_HOME, outside_project, validate_layout


REPO = Path(__file__).resolve().parents[2]
SANDBOX = Path("/usr/bin/sandbox-exec")
LAUNCHCTL = Path("/bin/launchctl")
INTERVAL_SECONDS = 60
RUN_TIMEOUT_SECONDS = 480
HOST_LOG_MAX_BYTES = 262144
HOST_LOG_ENTRY_MAX_BYTES = 16384
CA_BUNDLE = Path("/private/etc/ssl/cert.pem")
IMPORTANT_ALERTS = {
    "자동화 반복 실패", "자동화 반복 중단", "중요 자료 확인", "프로젝트 업데이트 검토",
    "신규 버전 배포 완료",
}


def sandbox_string(path: Path) -> str:
    return json.dumps(str(path), ensure_ascii=False)


def path_rules(operation: str, literals: set[Path], subpaths: set[Path]) -> str:
    filters = [f"(literal {sandbox_string(path)})" for path in sorted(literals)]
    filters.extend(f"(subpath {sandbox_string(path)})" for path in sorted(subpaths))
    return f"(allow {operation} {' '.join(filters)})"


def timezone_paths() -> set[Path]:
    return {path.resolve() for path in (Path("/usr/share/zoneinfo"), Path("/usr/lib/zoneinfo"),
                                        Path("/usr/share/lib/zoneinfo"), Path("/etc/zoneinfo")) if path.is_dir()}


def user_home() -> Path:
    return Path(pwd.getpwuid(os.getuid()).pw_dir).resolve() if os.name == "posix" else Path.home().resolve()


def homebrew_openssl_files(root: Path, major: int) -> set[Path]:
    """Return only exact Homebrew SSL runtime files for this interpreter's ABI."""
    if type(major) is not int or major < 3:
        return set()
    formula = f"openssl@{major}"
    cellar = root / "Cellar" / formula
    files = set()
    for name in ("ssl", "crypto"):
        filename = f"lib{name}.{major}.dylib"
        alias = root / "opt" / formula / "lib" / filename
        try:
            target = alias.resolve(strict=True)
            parts = target.relative_to(cellar).parts
        except (OSError, ValueError, RuntimeError):
            continue
        if (len(parts) == 3 and re.fullmatch(r"[0-9][0-9A-Za-z._-]*", parts[0])
                and parts[1:] == ("lib", filename) and target.is_file()):
            files.update((alias, target))
    return files


def python_paths() -> tuple[Path, set[Path], set[Path]]:
    executable = Path(sys.executable).resolve(strict=True)
    prefix = Path(sys.base_prefix).resolve(strict=True)
    if prefix in {Path("/"), user_home()} or not executable.is_relative_to(prefix):
        raise ValueError("Use an installed system Python3, outside a virtual environment")
    executables = {executable}
    framework = prefix / "Resources/Python.app/Contents/MacOS/Python"
    if framework.is_file():
        executables.add(framework.resolve())
    literals = {prefix / "Python", Path(sysconfig.get_path("stdlib")).parent / (
        f"python{sys.version_info.major}{sys.version_info.minor}.zip"
    )}
    library = Path(sysconfig.get_config_var("LIBDIR") or (prefix / "lib")).resolve()
    for pattern in ("libpython*.dylib", "libssl*.dylib", "libcrypto*.dylib"):
        literals.update(path.resolve() for path in library.glob(pattern))
    if sys.platform == "darwin":
        for root in (Path("/opt/homebrew"), Path("/usr/local")):
            if prefix.is_relative_to(root / "Cellar"):
                import ssl
                literals.update(homebrew_openssl_files(root, ssl.OPENSSL_VERSION_INFO[0]))
                break
    return executable, executables, literals


def metric_paths(config: Path, drop: Path) -> set[Path]:
    settings = json.loads(config.read_bytes())
    result = set()
    for alias, project in settings.get("projects", {}).items():
        if not re.fullmatch(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*", alias) or len(alias) > 32:
            raise ValueError("Invalid metric directory alias")
        if project.get("enabled") is True:
            result.add(outside_project(drop / alias))
    return result


def metric_rule(path: Path) -> str:
    # Use character classes for metacharacters so space and dash remain literal.
    literals = {char: f"[{char}]" for char in ".*+?(){}|^$[]"}
    literals["^"] = "[\\^]"
    literals["]"] = "[]]"
    literals["\\"] = "[\\\\]"
    directory = "".join(literals.get(char, char) for char in str(path))
    digit = "[0-9a-f]"
    event = "-".join((digit * 8, digit * 4, "4" + digit * 3,
                      "[89ab]" + digit * 3, digit * 12)) + "[.]json"
    return f'(allow file-read* (regex #{json.dumps("^" + directory + "/" + event + "$", ensure_ascii=False)}))'


def sandbox_profile(state: Path, config: Path, drop: Path) -> str:
    _, executables, python_libraries = python_paths()
    metric_directories = metric_paths(config, drop)
    literals = {
        Path("/"), Path("/dev/null"), Path("/dev/urandom"),
        CA_BUNDLE, Path("/private/etc/hosts"), Path("/private/etc/resolv.conf").resolve(),
        REPO / "VERSION", REPO / "scripts", REPO / "scripts/central_qa.py", config,
    } | executables | python_libraries | set(drop.parents) | set(state.parents) | metric_directories | {drop}
    subpaths = {
        Path("/System/Library"), Path("/usr/lib"),
        Path("/System/Cryptexes/OS/System/Library/dyld").resolve(),
        Path(sysconfig.get_path("stdlib")).resolve(),
        REPO / "scripts/centralqa", state,
    } | timezone_paths()
    parents = {parent for path in literals | subpaths for parent in path.parents} | {
        Path("/var"), Path("/etc"), Path("/usr/share/zoneinfo"),
    }
    return "\n".join((
        "(version 1)",
        "(deny default)",
        path_rules("process-exec", executables, set()),
        path_rules("file-read*", literals, subpaths),
        *(metric_rule(path) for path in sorted(metric_directories)),
        path_rules("file-read-metadata", parents, set()),
        path_rules("file-write*", set(), {state}),
        '(allow sysctl-read)',
        '(allow network-outbound (remote tcp "*:443") (literal "/private/var/run/mDNSResponder"))',
    ))


def private_environment(state: Path) -> dict[str, str]:
    return {
        "HOME": "/var/empty", "PATH": "/usr/bin:/bin", "LC_ALL": "C", "PYTHONUTF8": "1",
        SANDBOX_OWNER_HOME: str(user_home()),
        "TZ": "Asia/Seoul", "PYTHONTZPATH": os.pathsep.join(map(str, sorted(timezone_paths()))),
        "TMPDIR": str(state), "SSL_CERT_FILE": str(CA_BUNDLE),
    }


def sandbox_command(state: Path, config: Path, drop: Path, *arguments: str) -> list[str]:
    if sys.platform != "darwin" or not SANDBOX.is_file():
        raise ValueError("Scheduled CENTRAL-QA requires macOS sandbox-exec. No unsandboxed run was started.")
    executable, _, _ = python_paths()
    return [str(SANDBOX), "-p", sandbox_profile(state, config, drop),
            str(executable), "-S", "-B", *arguments]


def append_log(state: Path, name: str, output: str) -> None:
    entry = output.encode("utf-8", errors="replace")
    if len(entry) > HOST_LOG_ENTRY_MAX_BYTES:
        entry = entry[:HOST_LOG_ENTRY_MAX_BYTES] + b"\n[output truncated]\n"
    state_fd = os.open(state, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW | os.O_NONBLOCK
        with os.fdopen(os.open(name, flags, 0o600, dir_fd=state_fd), "ab") as stream:
            details = os.fstat(stream.fileno())
            if not stat.S_ISREG(details.st_mode) or details.st_uid != os.getuid() or details.st_nlink != 1:
                raise ValueError(f"Invalid scheduler log: {name}")
            if details.st_size + len(entry) > HOST_LOG_MAX_BYTES:
                stream.truncate(0)
            stream.write(entry)
    finally:
        os.close(state_fd)


def tick_has_work(output: str) -> bool:
    try:
        data = json.loads(output)
    except ValueError:
        return True
    return not isinstance(data, dict) or bool(data.get("runs") or data.get("remaining_due"))


def read_alert_file(path: Path) -> dict:
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return {}
    with os.fdopen(fd, "rb") as stream:
        details = os.fstat(stream.fileno())
        if not stat.S_ISREG(details.st_mode) or details.st_nlink != 1 or details.st_size > 4 * 1024**2:
            raise ValueError("Invalid local alert file")
        data = json.load(stream)
    if not isinstance(data, dict):
        raise ValueError("Invalid local alert object")
    return data


def local_notification(reason: str) -> bool:
    program = """on run argv
        display notification ((item 1 of argv) & " — 로컬 보고서를 확인하세요.") with title "AAPF CENTRAL-QA"
    end run"""
    result = subprocess.run(["/usr/bin/osascript", "-e", program, "--", reason],
                            capture_output=True, timeout=12, env={"PATH": "/usr/bin:/bin"})
    return result.returncode == 0


def deliver_alerts(state: Path) -> int:
    import fcntl

    fd = os.open(state / "notifications.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK,
                 0o600)
    with os.fdopen(fd, "rb") as lock:
        details = os.fstat(lock.fileno())
        if not stat.S_ISREG(details.st_mode) or details.st_nlink != 1:
            raise ValueError("Invalid local notifications lock")
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0
        return deliver_pending_alerts(state)


def deliver_pending_alerts(state: Path) -> int:
    alerts = read_alert_file(state / "alerts.json")
    receipt = state / "notifications.json"
    delivered = read_alert_file(receipt)
    sent = 0
    for key, item in alerts.items():
        if key in delivered or not isinstance(item, dict) or item.get("reason") not in IMPORTANT_ALERTS:
            continue
        if not local_notification(item["reason"]):
            append_log(state, "host.stderr.log", "CENTRAL-QA local notification was refused.\n")
            break
        delivered[key] = True
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=state, prefix=".aapf-", delete=False) as staged:
            temporary = Path(staged.name)
            try:
                json.dump(delivered, staged)
                staged.close()
                os.replace(temporary, receipt)
            finally:
                temporary.unlink(missing_ok=True)
        sent += 1
        if sent == 4:
            break
    return sent


def run_sandbox(state: Path, config: Path, drop: Path, *arguments: str, scheduled=False) -> int:
    command = sandbox_command(state, config, drop, *arguments)
    with subprocess.Popen(command, cwd=state, env=private_environment(state), start_new_session=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                          encoding="utf-8", errors="replace") as child:
        try:
            output, errors = child.communicate(timeout=RUN_TIMEOUT_SECONDS)
            status = child.returncode
        except subprocess.TimeoutExpired:
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            output, errors = child.communicate()
            errors += f"CENTRAL-QA exceeded {RUN_TIMEOUT_SECONDS}s\n"
            status = 124
    if scheduled:
        if output and (status or tick_has_work(output)):
            append_log(state, "host.stdout.log", output)
        if errors or status:
            append_log(state, "host.stderr.log", errors or f"CENTRAL-QA exited {status}\n")
    else:
        print(output, end="")
        print(errors, end="", file=sys.stderr)
    return status


def private_owner(path: Path) -> None:
    details = path.stat()
    if os.name == "posix" and (details.st_uid != os.getuid() or details.st_mode & (stat.S_IWGRP | stat.S_IWOTH)):
        raise ValueError(f"Path must be owned by the current user and not writable by others: {path}")


def load_paths(state: Path, config: Path) -> tuple[Path, Path, Path]:
    config = outside_project(config)
    if not config.is_file():
        raise ValueError(f"Missing CENTRAL-QA config file: {config}")
    private_owner(config)
    settings = json.loads(config.read_bytes())
    state, config, drop = validate_layout(state, config, Path(settings["drop_dir"]), REPO)
    if REPO.is_relative_to(drop) or user_home().is_relative_to(drop):
        raise ValueError("Use a dedicated metrics export directory")
    if not drop.is_dir():
        raise ValueError(f"Missing metrics export directory: {drop}")
    private_owner(drop)
    if state.exists():
        if not state.is_dir():
            raise ValueError(f"State is not a directory: {state}")
        private_owner(state)
    return state, config, drop


def label() -> str:
    return "com.aapf.central-qa." + hashlib.sha256(os.fsencode(REPO)).hexdigest()[:12]


def launch_agent(state: Path, config: Path) -> dict:
    executable, _, _ = python_paths()
    return {
        "Label": label(),
        "ProgramArguments": [str(executable), "-S", "-B", str(Path(__file__).resolve()),
                             "--state", str(state), "--config", str(config), "tick"],
        "StartInterval": INTERVAL_SECONDS,
        "RunAtLoad": True,
        "ProcessType": "Background",
        "WorkingDirectory": str(state),
        "EnvironmentVariables": {"HOME": "/var/empty", "PATH": "/usr/bin:/bin", "LC_ALL": "C", "PYTHONUTF8": "1"},
    }


def service_target() -> tuple[str, str]:
    domain = f"gui/{os.getuid()}"
    return domain, f"{domain}/{label()}"


def launchctl(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([str(LAUNCHCTL), *args], capture_output=True, text=True, timeout=30)


def inspect(state: Path, config: Path, path: Path) -> dict:
    supported = sys.platform == "darwin" and SANDBOX.is_file() and LAUNCHCTL.is_file()
    spec = plistlib.dumps(launch_agent(state, config))
    present = path.is_file() or path.is_symlink()
    matching = present and not path.is_symlink() and path.read_bytes() == spec
    result = launchctl("print", service_target()[1]) if supported else None
    service = result.stdout if result is not None and result.returncode == 0 else None
    service_path = next((line.strip()[7:] for line in (service or "").splitlines()
                         if line.strip().startswith("path = ")), None)
    return {
        "label": label(), "plist": str(path), "installed": present, "matching": matching,
        "loaded": service is not None, "our_service": service_path == str(path),
        "sandbox_supported": supported, "service": service,
    }


def install(state: Path, config: Path, drop: Path, path: Path) -> dict:
    if sys.platform != "darwin" or not SANDBOX.is_file() or not LAUNCHCTL.is_file():
        raise ValueError("The CENTRAL-QA LaunchAgent requires macOS sandbox-exec and launchctl")
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    probe = "import socket, ssl; from zoneinfo import ZoneInfo; ZoneInfo('Asia/Seoul'); ssl.create_default_context()"
    if run_sandbox(state, config, drop, "-c", probe) != 0:
        raise ValueError("Sandbox runtime probe failed. The LaunchAgent was not installed.")
    current = inspect(state, config, path)
    if current["installed"] and not current["matching"]:
        raise ValueError(f"Existing LaunchAgent differs: {path}")
    if current["loaded"] and not (current["matching"] and current["our_service"]):
        raise ValueError(f"Another service is already registered as {label()}")
    if current["loaded"]:
        return current
    domain, _ = service_target()
    if launchctl("print", domain).returncode != 0:
        raise ValueError(f"No active macOS login domain: {domain}")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    created = False
    if not current["installed"]:
        with NamedTemporaryFile(dir=path.parent, prefix=".aapf-central-", delete=False) as staged:
            temporary = Path(staged.name)
            plistlib.dump(launch_agent(state, config), staged)
        try:
            os.link(temporary, path)
            created = True
        finally:
            temporary.unlink()
    result = launchctl("bootstrap", domain, str(path))
    current = inspect(state, config, path)
    if not (current["loaded"] and current["our_service"]):
        if created:
            path.unlink()
        raise ValueError(f"LaunchAgent bootstrap failed: {result.stderr.strip()}")
    return current


def uninstall(state: Path, config: Path, path: Path) -> dict:
    current = inspect(state, config, path)
    if current["installed"] and not current["matching"]:
        raise ValueError(f"Existing LaunchAgent differs: {path}")
    if current["loaded"]:
        if not current["our_service"] or not current["matching"]:
            raise ValueError(f"Another service is registered as {label()}")
        result = launchctl("bootout", service_target()[1])
        current = inspect(state, config, path)
        if current["loaded"]:
            raise ValueError(f"LaunchAgent bootout failed: {result.stderr.strip()}")
    if current["matching"]:
        path.unlink()
    return inspect(state, config, path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--config", required=True, type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("prepare", "install", "inspect", "uninstall", "tick", "notify"):
        commands.add_parser(command)
    runner = commands.add_parser("run")
    runner.add_argument("job")
    args = parser.parse_args()
    try:
        state, config, drop = load_paths(args.state, args.config)
        path = user_home() / "Library" / "LaunchAgents" / (label() + ".plist")
        if args.command == "prepare":
            print(plistlib.dumps(launch_agent(state, config)).decode(), end="")
            return 0
        if args.command in {"tick", "run"}:
            scheduled = args.command == "tick"
            job = ["tick"] if scheduled else ["run", args.job]
            status = run_sandbox(state, config, drop, str(REPO / "scripts/central_qa.py"),
                                 "--state", str(state), "--config", str(config), *job, scheduled=scheduled)
            if scheduled and status == 0:
                deliver_alerts(state)
            return status
        if args.command == "notify":
            print(json.dumps({"accepted": deliver_alerts(state)}))
            return 0
        if args.command == "install":
            result = install(state, config, drop, path)
        elif args.command == "uninstall":
            result = uninstall(state, config, path)
        else:
            result = inspect(state, config, path)
        print(json.dumps(result, indent=2))
        return 0
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as error:
        print(f"CENTRAL-QA host: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
