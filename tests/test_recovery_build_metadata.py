"""Build-input and artifact-provenance regressions for recovery CI."""
import importlib.util
from pathlib import Path
import unittest


SPEC = importlib.util.spec_from_file_location(
    "recovery_build_metadata",
    Path(__file__).resolve().parents[1] / "scripts" / "recovery_build_metadata.py",
)
MOD = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MOD)


class RecoveryBuildMetadataTests(unittest.TestCase):
    @staticmethod
    def env():
        return {
            "VR_MANIFEST_BRANCH": "twrp-11",
            "VR_DEVICE_TREE_BRANCH": "Android-11",
            "VR_MANIFEST_REV": "a" * 40,
            "VR_DEVICE_TREE_REV": "b" * 40,
            "GITHUB_SHA": "c" * 40,
            "GITHUB_RUN_ID": "123456",
        }

    @staticmethod
    def structure():
        return {
            "sha256": "d" * 64,
            "image_name": "recovery-hotdogb-EXPERIMENTAL-UNTESTED.img",
            "size_bytes": 79450112,
            "flash_ready": False,
        }

    def test_normal_branches_are_valid(self):
        self.assertEqual("twrp-11", MOD.validate_branch("twrp-11"))
        self.assertEqual("Android-11", MOD.validate_branch("Android-11"))
        self.assertEqual("hotdogb/test", MOD.validate_branch("hotdogb/test"))

    def test_shell_injection_or_invalid_refs_rejected(self):
        refs = (
            "",
            "$(curl example)",
            "main; echo unsafe",
            "twrp-11\nsudo",
            "../main",
            "foo//bar",
            "main/.lock",
            "main.lock",
            "foo/.",
            "-bad",
            "a" * 81,
        )
        for value in refs:
            with self.subTest(value=value):
                with self.assertRaises(MOD.ProvenanceError):
                    MOD.validate_branch(value)

    def test_records_exact_source_and_image_revisions(self):
        report = MOD.make_provenance(self.structure(), self.env())
        self.assertEqual("hotdogb", report["device"])
        self.assertEqual("a" * 40, report["manifest_commit"])
        self.assertEqual("b" * 40, report["device_tree_commit"])
        self.assertEqual("c" * 40, report["victorrecovery_repo_commit"])
        self.assertEqual("d" * 64, report["image_sha256"])
        for item in ("image_boot_tested", "device_compatibility_verified", "flash_ready", "signed_release"):
            self.assertIs(report[item], False)

    def test_refusal_if_validator_claims_flash_ready(self):
        structure = self.structure()
        structure["flash_ready"] = True
        with self.assertRaises(MOD.ProvenanceError):
            MOD.make_provenance(structure, self.env())

    def test_rejects_bad_image_digest_and_size(self):
        structure = self.structure()
        structure["sha256"] = "unknown"
        with self.assertRaises(MOD.ProvenanceError):
            MOD.make_provenance(structure, self.env())
        structure = self.structure()
        structure["size_bytes"] = True
        with self.assertRaises(MOD.ProvenanceError):
            MOD.make_provenance(structure, self.env())

    def test_rejects_missing_commit_revisions(self):
        environment = self.env()
        environment["VR_DEVICE_TREE_REV"] = ""
        with self.assertRaises(MOD.ProvenanceError):
            MOD.make_provenance(self.structure(), environment)


if __name__ == "__main__":
    unittest.main()
