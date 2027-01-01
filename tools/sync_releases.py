"""Discover releases for maintained plugins. Verify assets before changing the index."""
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

from validate import validate

REPOSITORY = "LJZ-Anonymity/Shortpad.Plugins"
PLUGINS = {
    "com.anonymity.ext.emptyrecyclebin": ("recyclebin", "EmptytheRecycleBin.dll"),
    "com.anonymity.ext.memorycleaner": ("memorycleaner", "MemoryCleaner.dll"),
}


def gh(*args):
    return subprocess.check_output(["gh", *args], text=True)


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
            import re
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
                    gh("attestation", "verify", str(target), "--repo", REPOSITORY,
                       "--signer-workflow", f"{REPOSITORY}/.github/workflows/release.yml",
                       "--source-ref", f"refs/tags/{tag}")
                    data = target.read_bytes()
                    url = f"https://github.com/{REPOSITORY}/releases/download/{tag}/{filename}"
                    if asset["browser_download_url"] != url:
                        raise ValueError("Unexpected asset URL")
                    plugin["versions"].insert(0, {
                        "version": version, "minHostApi": 5, "platforms": ["windows"],
                        "url": url, "sha256": hashlib.sha256(data).hexdigest(), "size": len(data),
                    })
                    existing.add(version)
                    changed = True
    validate(index)
    if changed:
        path.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
