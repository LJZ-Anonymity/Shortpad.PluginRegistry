"""Discover releases for maintained plugins. Verify assets before changing the index."""
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

from validate import validate

REPOSITORY = "LJZ-Anonymity/Shortpad.Plugins"
PLUGINS = {
    "com.anonymity.ext.emptyrecyclebin": ("recyclebin", "EmptytheRecycleBin.dll"),
    "com.anonymity.ext.memorycleaner": ("memorycleaner", "MemoryCleaner.dll"),
}
# 这些已发布版本早于清单资产。数据从对应的已签名发布标签核对。
LEGACY = {
    ("com.anonymity.ext.emptyrecyclebin", "1.0.0"): (5, ["windows"]),
    ("com.anonymity.ext.memorycleaner", "1.0.0"): (5, ["windows"]),
    ("com.anonymity.ext.memorycleaner", "1.0.1"): (5, ["windows"]),
}


def gh(*args):
    return subprocess.check_output(["gh", *args], text=True)


def validate_metadata(data, plugin_id, version, digest, size):
    if not isinstance(data, dict) or type(data.get("schemaVersion")) is not int or data["schemaVersion"] != 1:
        raise ValueError("Invalid release metadata schema")
    platforms = data.get("platforms")
    if (data.get("id") != plugin_id or data.get("version") != version or data.get("sha256") != digest
            or type(data.get("size")) is not int or data["size"] != size
            or type(data.get("minHostApi")) is not int or data["minHostApi"] < 1
            or not isinstance(platforms, list) or not platforms
            or any(not isinstance(p, str) or p not in {"portable", "windows", "linux", "macos"} for p in platforms)
            or len(set(platforms)) != len(platforms) or ("portable" in platforms and len(platforms) != 1)):
        raise ValueError("Release metadata does not match the verified DLL")
    return data["minHostApi"], platforms


def verify_asset(path, tag):
    gh("attestation", "verify", str(path), "--repo", REPOSITORY,
       "--signer-workflow", f"{REPOSITORY}/.github/workflows/release.yml",
       "--source-ref", f"refs/tags/{tag}")


def main():
    path = Path("index.json")
    index = json.loads(path.read_text(encoding="utf-8"))
    validate(index)
    changed = False
    with tempfile.TemporaryDirectory() as temp:
        for plugin in index["plugins"]:
            spec = PLUGINS.get(plugin["id"])
            if not spec or plugin["repository"] != f"https://github.com/{REPOSITORY}":
                continue
            prefix, filename = spec
            releases = json.loads(gh("api", "--paginate", "--slurp",
                                     f"repos/{REPOSITORY}/releases"))
            existing = {v["version"] for v in plugin["versions"]}
            for page in releases:
                for release in page:
                    tag = release["tag_name"]
                    match = re.fullmatch(re.escape(prefix) + r"-v(\d+\.\d+\.\d+)", tag)
                    if not match or release["draft"] or release["prerelease"]:
                        continue
                    version = match[1]
                    if version in existing:
                        continue
                    assets = [a for a in release["assets"] if a["name"] == filename]
                    if len(assets) != 1:
                        raise ValueError(f"Missing or duplicate asset: {tag}")
                    asset = assets[0]
                    target = Path(temp) / filename
                    target.unlink(missing_ok=True)
                    gh("release", "download", tag, "--repo", REPOSITORY, "--pattern", filename,
                       "--dir", temp)
                    if not 0 < target.stat().st_size <= 64 * 1024 * 1024:
                        raise ValueError("Invalid asset size")
                    verify_asset(target, tag)
                    data = target.read_bytes()
                    digest = hashlib.sha256(data).hexdigest()
                    url = f"https://github.com/{REPOSITORY}/releases/download/{tag}/{filename}"
                    if asset["browser_download_url"] != url:
                        raise ValueError("Unexpected asset URL")
                    metadata_name = filename + ".manifest.json"
                    metadata_assets = [a for a in release["assets"] if a["name"] == metadata_name]
                    if metadata_assets:
                        if len(metadata_assets) != 1 or metadata_assets[0]["browser_download_url"] != url + ".manifest.json":
                            raise ValueError("Unexpected metadata asset")
                        metadata = Path(temp) / metadata_name
                        metadata.unlink(missing_ok=True)
                        gh("release", "download", tag, "--repo", REPOSITORY, "--pattern", metadata_name, "--dir", temp)
                        if not 0 < metadata.stat().st_size <= 65536:
                            raise ValueError("Invalid metadata size")
                        verify_asset(metadata, tag)
                        api, platforms = validate_metadata(json.loads(metadata.read_text(encoding="utf-8")),
                                                           plugin["id"], version, digest, len(data))
                    else:
                        legacy = LEGACY.get((plugin["id"], version))
                        if legacy is None:
                            raise ValueError(f"Missing signed release metadata: {tag}")
                        api, platforms = legacy
                    plugin["versions"].insert(0, {
                        "version": version, "minHostApi": api, "platforms": platforms,
                        "url": url, "sha256": digest, "size": len(data),
                    })
                    existing.add(version)
                    changed = True
    validate(index)
    if changed:
        path.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
