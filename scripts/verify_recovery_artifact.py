#!/usr/bin/env python3
"""Structural preflight for EXPERIMENTAL Android boot/recovery image artifacts.

No test here demonstrates device compatibility, recovery decryption, rollback,
or a safe flash. This intentionally does not issue adb/fastboot commands.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import sys


class RecoveryImageError(ValueError):
    """An image failed a necessary (not sufficient) release prerequisite."""


def _aligned(value: int, block: int) -> int:
    return ((value + block - 1) // block) * block


def validate_image(path: Path) -> dict[str, object]:
    if not path.is_file():
        raise RecoveryImageError("recovery image is missing")
    size = path.stat().st_size
    if size < 4096:
        raise RecoveryImageError("image is too small to contain a boot header and payload")
    with path.open("rb") as source:
        header = source.read(48)
    if len(header) < 48 or header[:8] != b"ANDROID!":
        raise RecoveryImageError("not an Android boot image (missing ANDROID! magic)")
    kernel_size = struct.unpack_from("<I", header, 8)[0]
    ramdisk_size = struct.unpack_from("<I", header, 16)[0]
    second_size = struct.unpack_from("<I", header, 24)[0]
    page_size = struct.unpack_from("<I", header, 36)[0]
    header_version = struct.unpack_from("<I", header, 40)[0]
    if header_version not in (0, 1, 2):
        raise RecoveryImageError("unsupported boot image header version; review manually")
    if page_size not in (2048, 4096, 8192, 16384):
        raise RecoveryImageError("implausible boot image page size")
    if kernel_size == 0 or ramdisk_size == 0:
        raise RecoveryImageError("kernel or recovery ramdisk is empty")
    minimum_size = page_size + sum(
        _aligned(part, page_size) for part in (kernel_size, ramdisk_size, second_size)
    )
    if size < minimum_size:
        raise RecoveryImageError("image is truncated relative to declared payload sizes")
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return {
        "format": "android-bootimg",
        "image_name": path.name,
        "size_bytes": size,
        "header_version": header_version,
        "page_size_bytes": page_size,
        "kernel_size_bytes": kernel_size,
        "ramdisk_size_bytes": ramdisk_size,
        "sha256": digest.hexdigest(),
        "boot_tested": False,
        "flash_ready": False,
        "compatibility_verified": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path, help="recovery image to inspect without flashing")
    parser.add_argument("--report", type=Path, help="optional JSON report output")
    parser.add_argument("--expected-sha256", help="known SHA-256 digest from a separate trusted source")
    args = parser.parse_args()
    try:
        report = validate_image(args.image)
        expected = args.expected_sha256
        if expected is not None and report["sha256"] != expected.lower():
            raise RecoveryImageError("image SHA-256 does not match the independently supplied digest")
        text = json.dumps(report, indent=2, sort_keys=True) + "\n"
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(text, encoding="utf-8")
        print(text, end="")
        return 0
    except (OSError, RecoveryImageError) as error:
        print(f"Recovery preflight failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
