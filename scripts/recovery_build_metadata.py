#!/usr/bin/env python3
"""Validate experimental recovery build refs and emit non-authoritative provenance.

This script does not build, sign, certify, release, install, or flash an image.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import sys


SAFE_REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,79}$")
HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")


class ProvenanceError(ValueError):
    pass


def validate_branch(ref: str) -> str:
    if (
        not SAFE_REF.fullmatch(ref)
        or ref.endswith(("/", ".", ".lock"))
        or ".." in ref
        or "//" in ref
        or "/." in ref
        or ".lock/" in ref
    ):
        raise ProvenanceError("unsafe or invalid source branch name")
    return ref


def make_provenance(image_report: dict, environment: dict[str, str]) -> dict:
    expected = ("VR_MANIFEST_BRANCH", "VR_DEVICE_TREE_BRANCH")
    for key in expected:
        validate_branch(environment.get(key, ""))
    for key in ("VR_MANIFEST_REV", "VR_DEVICE_TREE_REV", "GITHUB_SHA"):
        if not HEX40.fullmatch(environment.get(key, "")):
            raise ProvenanceError("missing or invalid commit SHA for " + key)
    digest = image_report.get("sha256", "")
    if not isinstance(digest, str) or not HEX64.fullmatch(digest):
        raise ProvenanceError("missing or invalid image digest in STRUCTURE.json")
    if image_report.get("flash_ready") is not False:
        raise ProvenanceError("image structure report must not claim flash readiness")
    size = image_report.get("size_bytes")
    if type(size) is not int or size <= 0:
        raise ProvenanceError("invalid verified image size")
    return {
        "schema": "victorrecovery.experimental-build-provenance.v1",
        "device": "hotdogb",
        "image_name": image_report.get("image_name"),
        "image_sha256": digest,
        "image_size_bytes": size,
        "manifest_branch": environment["VR_MANIFEST_BRANCH"],
        "manifest_commit": environment["VR_MANIFEST_REV"],
        "device_tree_branch": environment["VR_DEVICE_TREE_BRANCH"],
        "device_tree_commit": environment["VR_DEVICE_TREE_REV"],
        "victorrecovery_repo_commit": environment["GITHUB_SHA"],
        "actions_run_id": environment.get("GITHUB_RUN_ID", ""),
        "image_boot_tested": False,
        "device_compatibility_verified": False,
        "flash_ready": False,
        "signed_release": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("validate", help="validate branch refs before any source sync")
    check.add_argument("manifest_branch")
    check.add_argument("device_tree_branch")
    record = sub.add_parser("record", help="emit a non-signed build provenance JSON")
    record.add_argument("structure_json", type=Path)
    record.add_argument("output_json", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "validate":
            validate_branch(args.manifest_branch)
            validate_branch(args.device_tree_branch)
        else:
            report = json.loads(args.structure_json.read_text(encoding="utf-8"))
            metadata = make_provenance(report, dict(os.environ))
            args.output_json.parent.mkdir(parents=True, exist_ok=True)
            args.output_json.write_text(
                json.dumps(metadata, indent=2, sort_keys=True) + "\n", encoding="utf-8"
            )
        return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print("Recovery build metadata validation failed: " + str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
