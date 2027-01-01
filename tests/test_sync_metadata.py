import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from sync_releases import validate_metadata


class ReleaseMetadataTests(unittest.TestCase):
    def test_reads_real_platform_and_api_values(self):
        metadata = {"schemaVersion": 1, "id": "com.example.test", "version": "2.0.0",
                    "minHostApi": 10, "platforms": ["linux", "macos"], "sha256": "a" * 64, "size": 123}
        self.assertEqual(validate_metadata(metadata, "com.example.test", "2.0.0", "a" * 64, 123),
                         (10, ["linux", "macos"]))

    def test_rejects_mismatches_and_invalid_platforms(self):
        metadata = {"schemaVersion": 1, "id": "com.example.test", "version": "2.0.0",
                    "minHostApi": 10, "platforms": ["portable"], "sha256": "a" * 64, "size": 123}
        for key, value in [("id", "other"), ("version", "1.0.0"), ("sha256", "b" * 64),
                           ("size", 124), ("minHostApi", True), ("platforms", ["portable", "windows"]),
                           ("platforms", ["linux", "linux"]), ("platforms", ["unknown"])]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                validate_metadata({**metadata, key: value}, "com.example.test", "2.0.0", "a" * 64, 123)
