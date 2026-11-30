#!/usr/bin/env python3
"""Read-only structural preflight for experimental Android boot/recovery images.

Supports legacy boot header v0, v1 and v2, including recovery DTBO and DTB
sections. This verifies structure and SHA-256, NOT authenticity or safe flashing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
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
    if size < 2048:
        raise RecoveryImageError("image is too small to contain a legacy boot header")
    # The longest legacy header (v2) occupies 1660 bytes; page_size >= 2048.
    with path.open("rb") as source:
        header = source.read(1660)
    if len(header) < 1660 or header[:8] != b"ANDROID!":
        raise RecoveryImageError("not a complete legacy Android boot header (ANDROID! magic)")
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
    recovery_dtbo_size = 0
    recovery_dtbo_offset = 0
    dtb_size = 0

    if header_version >= 1:
        recovery_dtbo_size = struct.unpack_from("<I", header, 1632)[0]
        recovery_dtbo_offset = struct.unpack_from("<Q", header, 1636)[0]
        declared_header_size = struct.unpack_from("<I", header, 1644)[0]
        expected_header_size = 1648 if header_version == 1 else 1660
        if declared_header_size != expected_header_size:
            raise RecoveryImageError("invalid declared legacy boot header size")
        if recovery_dtbo_size:
            if recovery_dtbo_offset < minimum_size or recovery_dtbo_offset % page_size:
                raise RecoveryImageError("recovery DTBO offset overlaps payload or is not aligned")
            minimum_size = recovery_dtbo_offset + _aligned(recovery_dtbo_size, page_size)
    if header_version == 2:
        dtb_size = struct.unpack_from("<I", header, 1648)[0]
        if not dtb_size:
            raise RecoveryImageError("boot header v2 is missing required device tree blob")
        minimum_size += _aligned(dtb_size, page_size)
    if size < minimum_size:
        raise RecoveryImageError("image is truncated relative to declared payload sections")

    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return {
        "format": "android-bootimg",
        "image_name": path.name,
        "size_bytes": size,
        "minimum_declared_size_bytes": minimum_size,
        "header_version": header_version,
        "page_size_bytes": page_size,
        "kernel_size_bytes": kernel_size,
        "ramdisk_size_bytes": ramdisk_size,
        "recovery_dtbo_size_bytes": recovery_dtbo_size,
        "recovery_dtbo_offset_bytes": recovery_dtbo_offset,
        "device_tree_size_bytes": dtb_size,
        "sha256": digest.hexdigest(),
        "boot_tested": False,
        "flash_ready": False,
        "compatibility_verified": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path, help="recovery image to inspect without flashing")
    parser.add_argument("--report", type=Path, help="optional JSON report output")
    parser.add_argument("--expected-sha256", help="known SHA-256 from an independent trusted source")
    args = parser.parse_args()
    try:
        report = validate_image(args.image)
        expected = args.expected_sha256
        if expected is not None and report["sha256"] != expected.strip().lower():
            raise RecoveryImageError("image SHA-256 does not match independently supplied digest")
        output = json.dumps(report, indent=2, sort_keys=True) + "\n"
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(output, encoding="utf-8")
        print(output, end="")
        return 0
    except (OSError, RecoveryImageError) as error:
        print(f"Recovery preflight failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
