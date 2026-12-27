import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from validate import validate


def example():
    return {"schemaVersion": 1, "plugins": [{
        "id": "com.example.hello", "name": "Hello", "author": "Example",
        "description": "Shows a greeting", "license": "MIT",
        "repository": "https://github.com/example/hello",
        "versions": [{"version": "1.0.0", "minHostApi": 5,
                      "platforms": ["portable"],
                      "url": "https://github.com/example/hello/releases/download/v1.0.0/Hello.dll",
                      "sha256": "a" * 64, "size": 1234}]
    }]}


class RegistryTests(unittest.TestCase):
    def test_valid(self):
        validate(example())
        validate({"schemaVersion": 1, "plugins": []})

    def test_duplicate_id(self):
        index = example()
        index["plugins"].append(copy.deepcopy(index["plugins"][0]))
        index["plugins"][1]["id"] = "COM.EXAMPLE.HELLO"
        with self.assertRaises(ValueError):
            validate(index)

    def test_revocations(self):
        index = example()
        entry = {"id": "com.example.hello", "version": "1.0.0",
                 "sha256": "a" * 64, "reason": "Unsafe release"}
        index["revocations"] = [entry]
        validate(index)
        index["revocations"].append(entry.copy())
        with self.assertRaises(ValueError):
            validate(index)

    def test_invalid_version_fields(self):
        for key, value in [
            ("url", "https://evil.example/Hello.dll"),
            ("url", "https://github.com/example/other/releases/download/v1/Hello.dll"),
            ("url", "https://github.com/example/hello/releases/download/v1/%2e%2e.dll"),
            ("sha256", "bad"), ("size", 0), ("size", 64 * 1024 * 1024 + 1),
            ("minHostApi", True), ("platforms", ["portable", "windows"]),
            ("version", "../1.0"),
        ]:
            with self.subTest(key=key, value=value):
                index = example()
                index["plugins"][0]["versions"][0][key] = value
                with self.assertRaises(ValueError):
                    validate(index)


if __name__ == "__main__":
    unittest.main()
