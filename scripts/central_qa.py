#!/usr/bin/env python3
"""Run the AAPF CENTRAL-QA collector and local reporting jobs."""

import argparse
import json
import os
from pathlib import Path
import sys

from centralqa import metrics, runner, paths


ROOT = Path(__file__).resolve().parent.parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True, help="Local private state directory")
    parser.add_argument("--config", type=Path, required=True, help="Local configuration JSON")
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init")
    init.add_argument("--drop", type=Path, required=True, help="Separate metrics export inbox")
    run = commands.add_parser("run")
    run.add_argument("job", choices=runner.JOBS)
    commands.add_parser("tick")
    commands.add_parser("status")
    review = commands.add_parser("record-review", help="Record an original-source review from local JSON")
    review.add_argument("file", type=Path)
    export = commands.add_parser("export-event", help="Validate a project export read from stdin")
    export.add_argument("project")
    usage_report = commands.add_parser("usage-report", help="Compare a published turn with prior weekly observations")
    usage_report.add_argument("project")
    usage_report.add_argument("event_id")
    args = parser.parse_args()
    os.umask(0o077)
    if args.command == "init":
        result = runner.initialize(args.state, args.config, args.drop, ROOT)
    else:
        config_path = paths.outside_project(args.config)
        paths.private_file(config_path, config_path.lstat())
        config = runner.read_json(config_path)
        state, config_path, _ = paths.validate_layout(args.state, args.config, Path(config["drop_dir"]), ROOT)
        if args.command == "export-event":
            if not config["projects"].get(args.project, {}).get("enabled"):
                parser.error("project alias is not enabled in the local registry")
            result = {"exported": bool(metrics.export_event(
                sys.stdin.buffer.read(32769), args.project, Path(config["drop_dir"])
            ))}
        elif args.command == "record-review":
            result = runner.record_review(state, runner.read_json(args.file))
        elif args.command == "usage-report":
            result = metrics.usage_report(config, state, args.project, args.event_id)
        else:
            result = runner.dispatch(state, config, args.command, getattr(args, "job", None))
    print(json.dumps(result, ensure_ascii=False, default=str, indent=2))
    return int(isinstance(result, dict) and result.get("status") == "failed")


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError) as exc:
        print(f"CENTRAL-QA: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise SystemExit(2)
