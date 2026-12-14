"""Download a Minecraft Java client JAR from Mojang, for private asset conversion.

Does not run the client and never overwrites an existing file. Official version
metadata and the downloaded JAR are checked against their published SHA-1 and
size. The JAR is copyrighted and must not be committed to this repository.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
from urllib.parse import urlparse
from urllib.request import Request, urlopen


MANIFEST = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
MAX_METADATA = 8 * 1024 * 1024
MAX_JAR = 512 * 1024 * 1024


def check_url(url, host):
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname != host or parsed.username or parsed.password or parsed.port not in (None, 443):
        raise ValueError("unexpected Mojang download URL")


def fetch_bytes(url, host, limit):
    check_url(url, host)
    with urlopen(Request(url, headers={"User-Agent": "Pebble-asset-converter/1"}), timeout=60) as response:
        check_url(response.geturl(), host)
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Mojang metadata exceeds size limit")
    return data


def metadata(version):
    listing = json.loads(fetch_bytes(MANIFEST, "piston-meta.mojang.com", MAX_METADATA))
    candidates = [x for x in listing["versions"] if x["id"] == version and x["type"] == "release"]
    if len(candidates) != 1:
        raise ValueError("Minecraft release version not found")
    entry = candidates[0]
    raw = fetch_bytes(entry["url"], "piston-meta.mojang.com", MAX_METADATA)
    if hashlib.sha1(raw).hexdigest() != entry["sha1"]:
        raise ValueError("version metadata checksum mismatch")
    details = json.loads(raw)
    if details["id"] != version:
        raise ValueError("version metadata ID mismatch")
    client = details["downloads"]["client"]
    if type(client["size"]) is not int or not 0 < client["size"] <= MAX_JAR:
        raise ValueError("unexpected Minecraft client size")
    if len(client["sha1"]) != 40 or any(c not in "0123456789abcdef" for c in client["sha1"]):
        raise ValueError("invalid client checksum")
    return client


def file_sha1(path):
    digest = hashlib.sha1()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download(version, output):
    client = metadata(version)
    output = Path(output)
    if output.exists():
        if output.is_file() and output.stat().st_size == client["size"] and file_sha1(output) == client["sha1"]:
            return False
        raise FileExistsError(f"refusing to overwrite existing file: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    check_url(client["url"], "piston-data.mojang.com")
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=output.parent, prefix="minecraft-", suffix=".part", delete=False) as target:
            temporary = Path(target.name)
            digest, size = hashlib.sha1(), 0
            with urlopen(Request(client["url"], headers={"User-Agent": "Pebble-asset-converter/1"}), timeout=60) as response:
                check_url(response.geturl(), "piston-data.mojang.com")
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    size += len(chunk)
                    if size > client["size"]:
                        raise ValueError("client download exceeds expected size")
                    digest.update(chunk)
                    target.write(chunk)
        if size != client["size"] or digest.hexdigest() != client["sha1"]:
            raise ValueError("client download failed size or SHA-1 verification")
        # Same-directory hard link is atomic and will not overwrite an existing file.
        os.link(temporary, output)
        return True
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", default="26.3")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    created = download(args.version, args.output)
    print(("Downloaded and verified: " if created else "Verified existing file: ") + args.output)
    print("Keep the client JAR private; it is not included in the project.")


if __name__ == "__main__":
    main()
