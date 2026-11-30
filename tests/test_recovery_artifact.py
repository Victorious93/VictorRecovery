"""Unit tests for structural (not hardware) recovery artifact checks."""
import importlib.util
from pathlib import Path
import struct
import tempfile
import unittest


SPEC = importlib.util.spec_from_file_location(
    "recovery_artifact", Path(__file__).resolve().parents[1] / "scripts" / "verify_recovery_artifact.py"
)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class RecoveryArtifactTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.image = Path(self.tmp.name) / "recovery.img"

    def write_image(self, *, kernel=2300, ramdisk=1200, page=4096, version=2, second=0):
        header = bytearray(page)
        header[:8] = b"ANDROID!"
        for offset, value in ((8, kernel), (16, ramdisk), (24, second), (36, page), (40, version)):
            struct.pack_into("<I", header, offset, value)
        payload = bytes(header) + b"K" * MODULE._aligned(kernel, page) + b"R" * MODULE._aligned(ramdisk, page)
        if second:
            payload += b"S" * MODULE._aligned(second, page)
        self.image.write_bytes(payload)

    def test_valid_legacy_header_is_checked_and_always_marked_untested(self):
        self.write_image()
        result = MODULE.validate_image(self.image)
        self.assertEqual(result["format"], "android-bootimg")
        self.assertEqual(result["header_version"], 2)
        self.assertEqual(result["page_size_bytes"], 4096)
        self.assertEqual(len(result["sha256"]), 64)
        self.assertIs(result["boot_tested"], False)
        self.assertIs(result["flash_ready"], False)
        self.assertIs(result["compatibility_verified"], False)

    def test_missing_image_rejected(self):
        with self.assertRaises(MODULE.RecoveryImageError):
            MODULE.validate_image(self.image)

    def test_non_android_file_rejected(self):
        self.image.write_bytes(b"not a boot image" * 512)
        with self.assertRaisesRegex(MODULE.RecoveryImageError, "magic"):
            MODULE.validate_image(self.image)

    def test_truncated_payload_rejected(self):
        self.write_image()
        self.image.write_bytes(self.image.read_bytes()[:-512])
        with self.assertRaisesRegex(MODULE.RecoveryImageError, "truncated"):
            MODULE.validate_image(self.image)

    def test_zero_kernel_rejected(self):
        self.write_image(kernel=0)
        with self.assertRaisesRegex(MODULE.RecoveryImageError, "empty"):
            MODULE.validate_image(self.image)

    def test_unsupported_header_rejected(self):
        self.write_image(version=4)
        with self.assertRaisesRegex(MODULE.RecoveryImageError, "unsupported"):
            MODULE.validate_image(self.image)

    def test_unsupported_page_size_rejected(self):
        self.write_image()
        raw = bytearray(self.image.read_bytes())
        struct.pack_into("<I", raw, 36, 12345)
        self.image.write_bytes(raw)
        with self.assertRaisesRegex(MODULE.RecoveryImageError, "page size"):
            MODULE.validate_image(self.image)


if __name__ == "__main__":
    unittest.main()
