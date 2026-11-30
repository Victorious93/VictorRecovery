#!/usr/bin/env python3
"""Read-only verification of a boot-critical backup set before any restore.

Never flashes, unpacks, modifies images, mounts partitions or invokes adb.
A manifest and its checksums are NOT a trusted signature or device identity.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import stat
import sys


SCHEMA = "victorrecovery.boot-backup.v1"
MAX_MANIFEST_BYTES = 128 * 1024
MAX_ITEMS = 16
MAX_IMAGE_BYTES = 4 * 1024**3
PARTITION = re.compile(r"^(boot|vendor_boot|init_boot|recovery|dtbo|vbmeta)(?:_([ab]))?$")
FILENAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
DEVICE = re.compile(r"^[a-z0-9_-]{2,32}$")
SHA256 = re.compile(r"^[a-f0-9]{64}$")


class BackupError(ValueError):
    """A recovery backup failed a non-destructive integrity prerequisite."""


def _exact_keys(value: object, expected: set[str], label: str) -> dict:
    if not isinstance(value, dict) or set(value) != expected:
        raise BackupError(f"{label} must contain exactly: {', '.join(sorted(expected))}")
    return value


def _load_manifest(manifest: Path) -> dict:
    if not manifest.is_file() or manifest.is_symlink():
        raise BackupError("manifest must be an ordinary regular file")
    if manifest.stat().st_size > MAX_MANIFEST_BYTES:
        raise BackupError("manifest exceeds 128 KiB")
    try:
        document = json.loads(manifest.read_text(encoding="utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise BackupError("manifest is not valid UTF-8 JSON") from exc
    return _exact_keys(
        document, {"schema", "device", "created_utc", "images"}, "manifest"
    )


def verify_backup_set(manifest: Path, expected_device: str | None = None) -> dict[str, object]:
    doc = _load_manifest(manifest)
    if doc["schema"] != SCHEMA:
        raise BackupError("unsupported backup manifest schema")
    device = _exact_keys(doc["device"], {"codename"}, "device")
    codename = device["codename"]
    if not isinstance(codename, str) or not DEVICE.fullmatch(codename):
        raise BackupError("invalid source device codename")
    if expected_device is not None:
        if not DEVICE.fullmatch(expected_device):
            raise BackupError("invalid expected device codename")
        if expected_device != codename:
            raise BackupError("backup device codename does not match expected target")
    when = doc["created_utc"]
    if not isinstance(when, str) or not when.endswith("Z"):
        raise BackupError("created_utc must be UTC ISO 8601 ending Z")
    try:
        timestamp = datetime.fromisoformat(when[:-1] + "+00:00")
    except ValueError as exc:
        raise BackupError("invalid created_utc timestamp") from exc
    if timestamp.tzinfo != timezone.utc:
        raise BackupError("created_utc must be UTC")
    images = doc["images"]
    if not isinstance(images, list) or not 1 <= len(images) <= MAX_ITEMS:
        raise BackupError("images must contain 1..16 entries")

    root = manifest.resolve().parent
    checked: list[dict[str, object]] = []
    paths_seen: set[str] = set()
    partitions_seen: set[str] = set()
    for item in images:
        entry = _exact_keys(item, {"partition", "filename", "size_bytes", "sha256"}, "image")
        partition, filename, length, expected_sha = (
            entry["partition"], entry["filename"], entry["size_bytes"], entry["sha256"]
        )
        if not isinstance(partition, str) or not PARTITION.fullmatch(partition):
            raise BackupError("unsupported boot-critical partition")
        if not isinstance(filename, str) or not FILENAME.fullmatch(filename) or filename in (".", ".."):
            raise BackupError("image filename must be a plain name without path components")
        if not isinstance(length, int) or isinstance(length, bool) or not 0 < length <= MAX_IMAGE_BYTES:
            raise BackupError("image size must be 1 byte..4 GiB")
        if not isinstance(expected_sha, str) or not SHA256.fullmatch(expected_sha):
            raise BackupError("SHA-256 must be 64 lowercase hexadecimal characters")
        if filename in paths_seen or partition in partitions_seen:
            raise BackupError("duplicate image filename or partition")
        paths_seen.add(filename)
        partitions_seen.add(partition)

        path = root / filename
        try:
            info = path.lstat()
        except FileNotFoundError as exc:
            raise BackupError(f"image {filename} missing") from exc
        if not stat.S_ISREG(info.st_mode):
            raise BackupError(f"image {filename} must be an ordinary file, not a symlink or device")
        if path.resolve().parent != root:
            raise BackupError("image escapes the backup directory")
        if info.st_size != length:
            raise BackupError(f"image {filename} has a different length from the manifest")
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        if not hmac.compare_digest(digest.hexdigest(), expected_sha):
            raise BackupError(f"image {filename} failed SHA-256 integrity verification")
        checked.append({"partition": partition, "filename": filename, "size_bytes": length})

    return {
        "schema": SCHEMA,
        "backup_source_device": codename,
        "expected_device_verified": expected_device is not None,
        "images_verified": checked,
        "integrity_verified": True,
        "authenticity_verified": False,
        "partition_compatibility_verified": False,
        "restore_ready": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="path to existing manifest.json")
    parser.add_argument("--expect-device", help="actual target device codename from a separate probe")
    parser.add_argument("--report", type=Path, help="optional JSON status report; no image modifications")
    args = parser.parse_args()
    try:
        report = verify_backup_set(args.manifest, args.expect_device)
        output = json.dumps(report, indent=2, sort_keys=True) + "\n"
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(output, encoding="utf-8")
        print(output, end="")
        return 0
    except (OSError, BackupError) as exc:
        print(f"Boot backup verification failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
