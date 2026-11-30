"""Read-only, fail-closed verification tests for boot-critical backup manifests."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest


SPEC = importlib.util.spec_from_file_location(
    "backup_verifier", Path(__file__).resolve().parents[1] / "scripts" / "verify_boot_backup.py",
)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


class BootBackupVerifierTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.file = self.root / "boot_a.img"
        self.file.write_bytes(b"read-only tested boot image" * 100)
        self.manifest = self.root / "manifest.json"
        self.document = {
            "schema": MODULE.SCHEMA,
            "device": {"codename": "hotdogb"},
            "created_utc": "2026-11-30T18:00:00Z",
            "images": [{
                "partition": "boot_a",
                "filename": self.file.name,
                "size_bytes": self.file.stat().st_size,
                "sha256": hashlib.sha256(self.file.read_bytes()).hexdigest(),
            }],
        }
        self.save()

    def save(self):
        self.manifest.write_text(json.dumps(self.document), encoding="utf-8")

    def test_integrity_pass_does_not_claim_compatibility_or_restore_ready(self):
        status = MODULE.verify_backup_set(self.manifest, expected_device="hotdogb")
        self.assertTrue(status["integrity_verified"])
        self.assertTrue(status["expected_device_verified"])
        self.assertFalse(status["authenticity_verified"])
        self.assertFalse(status["partition_compatibility_verified"])
        self.assertFalse(status["restore_ready"])
        self.assertEqual(status["images_verified"][0]["partition"], "boot_a")

    def test_without_external_identity_target_is_not_verified(self):
        status = MODULE.verify_backup_set(self.manifest)
        self.assertFalse(status["expected_device_verified"])
        self.assertFalse(status["restore_ready"])

    def test_rejects_wrong_target_device(self):
        with self.assertRaisesRegex(MODULE.BackupError, "does not match"):
            MODULE.verify_backup_set(self.manifest, "avicii")

    def test_rejects_modified_image(self):
        self.file.write_bytes(b"x" + self.file.read_bytes()[1:])
        with self.assertRaisesRegex(MODULE.BackupError, "SHA-256"):
            MODULE.verify_backup_set(self.manifest, "hotdogb")

    def test_rejects_missing_image(self):
        self.file.unlink()
        with self.assertRaisesRegex(MODULE.BackupError, "missing"):
            MODULE.verify_backup_set(self.manifest)

    def test_rejects_symlink_image(self):
        other = self.root / "original"
        self.file.rename(other)
        self.file.symlink_to(other)
        with self.assertRaisesRegex(MODULE.BackupError, "not a symlink"):
            MODULE.verify_backup_set(self.manifest)

    def test_rejects_path_traversal(self):
        self.document["images"][0]["filename"] = "../boot_a.img"
        self.save()
        with self.assertRaisesRegex(MODULE.BackupError, "plain name"):
            MODULE.verify_backup_set(self.manifest)

    def test_rejects_absolute_paths(self):
        self.document["images"][0]["filename"] = "/etc/passwd"
        self.save()
        with self.assertRaisesRegex(MODULE.BackupError, "plain name"):
            MODULE.verify_backup_set(self.manifest)

    def test_rejects_duplicate_partition(self):
        second = dict(self.document["images"][0])
        second["filename"] = "other.img"
        self.document["images"].append(second)
        self.save()
        with self.assertRaisesRegex(MODULE.BackupError, "duplicate"):
            MODULE.verify_backup_set(self.manifest)

    def test_rejects_invalid_sizes_and_false_boolean_size(self):
        for value in (0, -1, True, "5", 5 * 1024**3):
            with self.subTest(value=value):
                self.document["images"][0]["size_bytes"] = value
                self.save()
                with self.assertRaisesRegex(MODULE.BackupError, "size must"):
                    MODULE.verify_backup_set(self.manifest)

    def test_rejects_unsupported_partition(self):
        self.document["images"][0]["partition"] = "userdata"
        self.save()
        with self.assertRaisesRegex(MODULE.BackupError, "unsupported"):
            MODULE.verify_backup_set(self.manifest)

    def test_rejects_extra_manifest_fields(self):
        self.document["flash_now"] = True
        self.save()
        with self.assertRaisesRegex(MODULE.BackupError, "exactly"):
            MODULE.verify_backup_set(self.manifest)

    def test_rejects_fabricated_or_bad_timestamp(self):
        self.document["created_utc"] = "yesterday"
        self.save()
        with self.assertRaisesRegex(MODULE.BackupError, "UTC"):
            MODULE.verify_backup_set(self.manifest)

    def test_rejects_large_manifest(self):
        self.manifest.write_text(" " * (MODULE.MAX_MANIFEST_BYTES + 1))
        with self.assertRaisesRegex(MODULE.BackupError, "exceeds"):
            MODULE.verify_backup_set(self.manifest)


if __name__ == "__main__":
    unittest.main()
