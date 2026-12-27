"""Validate the public registry without downloading or executing plugins."""
import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

ID = re.compile(r"[A-Za-z0-9]+(?:[.-][A-Za-z0-9]+)*\Z")
VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-([0-9A-Za-z]+(?:[.-][0-9A-Za-z]+)*))?\Z")
REPO = re.compile(r"https://github\.com/([A-Za-z0-9-]+)/([A-Za-z0-9_.-]+)\Z")
SHA = re.compile(r"[0-9a-f]{64}\Z")
PLATFORMS = {"portable", "windows", "linux", "macos"}
MAX_ASSET = 64 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def text(obj, key, limit=256):
    value = obj.get(key)
    require(isinstance(value, str) and 0 < len(value) <= limit
            and value.strip() == value and not any(ord(c) < 32 for c in value),
            f"invalid {key}")
    return value


def validate(index):
    require(isinstance(index, dict) and type(index.get("schemaVersion")) is int
            and index["schemaVersion"] == 1, "unsupported schemaVersion")
    plugins = index.get("plugins")
    require(isinstance(plugins, list), "plugins must be an array")
    revocations = index.get("revocations", [])
    require(isinstance(revocations, list), "revocations must be an array")
    revoked = set()
    for item in revocations:
        require(isinstance(item, dict), "revocation must be an object")
        plugin_id = text(item, "id", 128)
        version = text(item, "version", 64)
        digest = text(item, "sha256", 64)
        text(item, "reason", 1000)
        require(ID.fullmatch(plugin_id) and VERSION.fullmatch(version) and SHA.fullmatch(digest),
                "invalid revocation")
        key = (plugin_id.casefold(), version, digest)
        require(key not in revoked, "duplicate revocation")
        revoked.add(key)
    ids = set()
    for plugin in plugins:
        require(isinstance(plugin, dict), "plugin must be an object")
        plugin_id = text(plugin, "id", 128)
        require(ID.fullmatch(plugin_id), f"invalid id: {plugin_id}")
        require(plugin_id.casefold() not in ids, f"duplicate id: {plugin_id}")
        ids.add(plugin_id.casefold())
        for field in ("name", "author", "description", "license"):
            text(plugin, field, 1000 if field == "description" else 128)
        repo = text(plugin, "repository")
        match = REPO.fullmatch(repo)
        require(match and match.group(2) not in (".", ".."), f"invalid repository: {repo}")
        versions = plugin.get("versions")
        require(isinstance(versions, list) and versions, f"{plugin_id}: versions required")
        seen = set()
        for version in versions:
            require(isinstance(version, dict), "version must be an object")
            number = text(version, "version", 64)
            require(VERSION.fullmatch(number) and number not in seen, f"invalid or duplicate version: {number}")
            seen.add(number)
            api = version.get("minHostApi")
            require(type(api) is int and api >= 1, "invalid minHostApi")
            platforms = version.get("platforms")
            require(isinstance(platforms, list) and platforms
                    and all(isinstance(p, str) and p in PLATFORMS for p in platforms)
                    and len(set(platforms)) == len(platforms), "invalid platforms")
            require("portable" not in platforms or len(platforms) == 1, "portable must be used alone")
            asset = text(version, "url", 1024)
            url = urlsplit(asset)
            parts = url.path.split("/")
            require(url.scheme == "https" and url.netloc == "github.com" and not url.query
                    and not url.fragment and len(parts) == 7
                    and parts[1:3] == [match.group(1), match.group(2)]
                    and parts[3:5] == ["releases", "download"]
                    and re.fullmatch(r"[A-Za-z0-9_.-]+", parts[5])
                    and re.fullmatch(r"[A-Za-z0-9_.-]+\.dll", parts[6], re.IGNORECASE)
                    and ".." not in parts[5] and ".." not in parts[6]
                    and unquote(url.path) == url.path,
                    "asset must be a DLL in the declared GitHub repository release")
            digest = text(version, "sha256", 64)
            require(SHA.fullmatch(digest), "invalid sha256")
            size = version.get("size")
            require(type(size) is int and 0 < size <= MAX_ASSET, "invalid size")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("index", nargs="?", default="index.json", type=Path)
    args = parser.parse_args()
    try:
        validate(json.loads(args.index.read_text(encoding="utf-8")))
    except (OSError, ValueError) as error:
        print(f"Registry invalid: {error}", file=sys.stderr)
        return 1
    print("Registry valid.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
