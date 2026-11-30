"""Structure regression tests for Android legacy boot/recovery image sections."""
import importlib.util
from pathlib import Path
import struct
import tempfile
import unittest


SPEC = importlib.util.spec_from_file_location(
    "recovery_artifact",
    Path(__file__).resolve().parents[1] / "scripts" / "verify_recovery_artifact.py",
)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class RecoveryArtifactTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.image = Path(self.tmp.name) / "recovery.img"

    def write_image(
        self, *, kernel=2300, ramdisk=1200, page=4096,
        version=2, second=0, recovery_dtbo=900, dtb=500,
    ):
        header = bytearray(page)
        header[:8] = b"ANDROID!"
        for offset, value in (
            (8, kernel), (16, ramdisk), (24, second), (36, page), (40, version)
        ):
            struct.pack_into("<I", header, offset, value)
        result = bytes(header)
        for tag, length in ((b"K", kernel), (b"R", ramdisk), (b"S", second)):
            result += tag * MODULE._aligned(length, page)
        if version >= 1:
            dtbo_offset = len(result) if recovery_dtbo else 0
            struct.pack_into("<I", header, 1632, recovery_dtbo)
            struct.pack_into("<Q", header, 1636, dtbo_offset)
            struct.pack_into("<I", header, 1644, 1648 if version == 1 else 1660)
            result += b"O" * MODULE._aligned(recovery_dtbo, page)
        if version == 2:
            struct.pack_into("<I", header, 1648, dtb)
            result += b"D" * MODULE._aligned(dtb, page)
        self.image.write_bytes(bytes(header) + result[page:])

    def test_valid_v2_checks_dtb_dtbo_and_never_calls_image_flash_ready(self):
        self.write_image()
        report = MODULE.validate_image(self.image)
        self.assertEqual(report["format"], "android-bootimg")
        self.assertEqual(report["header_version"], 2)
        self.assertEqual(report["page_size_bytes"], 4096)
        self.assertEqual(report["recovery_dtbo_size_bytes"], 900)
        self.assertEqual(report["device_tree_size_bytes"], 500)
        self.assertEqual(report["minimum_declared_size_bytes"], self.image.stat().st_size)
        self.assertEqual(len(report["sha256"]), 64)
        for flag in ("boot_tested", "flash_ready", "compatibility_verified"):
            self.assertIs(report[flag], False)

    def test_versions_zero_and_one_supported(self):
        for version in (0, 1):
            with self.subTest(version=version):
                self.write_image(version=version)
                report = MODULE.validate_image(self.image)
                self.assertEqual(report["header_version"], version)
                self.assertEqual(report["device_tree_size_bytes"], 0)

    def test_missing_image_rejected(self):
        with self.assertRaises(MODULE.RecoveryImageError):
            MODULE.validate_image(self.image)

    def test_wrong_magic_rejected(self):
        self.write_image()
        data = bytearray(self.image.read_bytes())
        data[:8] = b"OTHER!!!"
        self.image.write_bytes(data)
        with self.assertRaisesRegex(MODULE.RecoveryImageError, "ANDROID!"):
            MODULE.validate_image(self.image)

    def test_truncated_ramdisk_rejected(self):
        self.write_image(version=0)
        self.image.write_bytes(self.image.read_bytes()[:-4096])
        with self.assertRaisesRegex(MODULE.RecoveryImageError, "truncated"):
            MODULE.validate_image(self.image)

    def test_truncated_recovery_dtbo_rejected(self):
        self.write_image(version=1)
        self.image.write_bytes(self.image.read_bytes()[:-4096])
        with self.assertRaisesRegex(MODULE.RecoveryImageError, "truncated"):
            MODULE.validate_image(self.image)

    def test_truncated_dtb_rejected(self):
        self.write_image(version=2)
        self.image.write_bytes(self.image.read_bytes()[:-4096])
        with self.assertRaisesRegex(MODULE.RecoveryImageError, "truncated"):
            MODULE.validate_image(self.image)

    def test_zero_dtb_in_v2_rejected(self):
        self.write_image(version=2, dtb=0)
        with self.assertRaisesRegex(MODULE.RecoveryImageError, "missing required device tree"):
            MODULE.validate_image(self.image)

    def test_overlapping_recovery_dtbo_offset_rejected(self):
        self.write_image()
        data = bytearray(self.image.read_bytes())
        struct.pack_into("<Q", data, 1636, 4096)
        self.image.write_bytes(data)
        with self.assertRaisesRegex(MODULE.RecoveryImageError, "overlaps"):
            MODULE.validate_image(self.image)

    def test_unaligned_recovery_dtbo_offset_rejected(self):
        self.write_image()
        data = bytearray(self.image.read_bytes())
        struct.pack_into("<Q", data, 1636, 4097 + 2 * 4096)
        self.image.write_bytes(data)
        with self.assertRaisesRegex(MODULE.RecoveryImageError, "aligned"):
            MODULE.validate_image(self.image)

    def test_incorrect_declared_header_size_rejected(self):
        self.write_image()
        data = bytearray(self.image.read_bytes())
        struct.pack_into("<I", data, 1644, 1648)
        self.image.write_bytes(data)
        with self.assertRaisesRegex(MODULE.RecoveryImageError, "header size"):
            MODULE.validate_image(self.image)

    def test_unsupported_header_rejected(self):
        self.write_image(version=4)
        with self.assertRaisesRegex(MODULE.RecoveryImageError, "unsupported"):
            MODULE.validate_image(self.image)

    def test_empty_kernel_rejected(self):
        self.write_image(kernel=0)
        with self.assertRaisesRegex(MODULE.RecoveryImageError, "empty"):
            MODULE.validate_image(self.image)

    def test_bad_page_size_rejected(self):
        self.write_image()
        data = bytearray(self.image.read_bytes())
        struct.pack_into("<I", data, 36, 12345)
        self.image.write_bytes(data)
        with self.assertRaisesRegex(MODULE.RecoveryImageError, "page size"):
            MODULE.validate_image(self.image)


if __name__ == "__main__":
    unittest.main()
