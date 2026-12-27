#!/usr/bin/env python3
"""Regenerates tools/mc_formats.json: the data pack and resource pack format of every Minecraft release.

Mojang only publishes the formats inside each client jar (`version.json`), so this reads that one file from every
release with HTTP range requests (a few KB per release, not the 40 MB jar). Run it when a new Minecraft version comes
out; CI never runs it, so the checks stay deterministic and offline.

    update_mc_formats.py [--first 1.21.3]
"""

import argparse
import io
import json
import urllib.request
import zipfile
from pathlib import Path

MANIFEST = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
OUT = Path(__file__).resolve().parent / "mc_formats.json"


class RangeFile(io.RawIOBase):
    """Read-only seekable file over a URL, fetching only the bytes that are read."""

    def __init__(self, url):
        self.url, self.pos = url, 0
        self.size = int(urllib.request.urlopen(urllib.request.Request(url, method="HEAD")).headers["Content-Length"])

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = {0: offset, 1: self.pos + offset, 2: self.size + offset}[whence]
        return self.pos

    def readinto(self, buffer):
        end = min(self.pos + len(buffer), self.size)
        if self.pos >= end:
            return 0
        request = urllib.request.Request(self.url, headers={"Range": f"bytes={self.pos}-{end - 1}"})
        data = urllib.request.urlopen(request).read()
        buffer[:len(data)] = data
        self.pos += len(data)
        return len(data)


def pack_formats(version):
    """(data, resource) major pack format of a manifest entry; old releases use plain numbers."""
    details = json.load(urllib.request.urlopen(version["url"]))
    jar = zipfile.ZipFile(io.BufferedReader(RangeFile(details["downloads"]["client"]["url"]), 65536))
    pack = json.loads(jar.read("version.json"))["pack_version"]
    return pack.get("data_major", pack.get("data")), pack.get("resource_major", pack.get("resource"))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--first", default="1.21.3", help="oldest release to include")
    args = parser.parse_args()
    releases = [v for v in json.load(urllib.request.urlopen(MANIFEST))["versions"] if v["type"] == "release"]
    ids = [v["id"] for v in releases]
    releases = releases[:ids.index(args.first) + 1]  # the manifest lists the newest first
    table = []
    for version in releases:
        data, resource = pack_formats(version)
        table.append({"version": version["id"], "data": data, "resource": resource})
        print(version["id"], data, resource)
    lines = ",\n".join("        " + json.dumps(row) for row in table)  # one release per line
    OUT.write_text('{\n    "releases": [\n' + lines + "\n    ]\n}\n", encoding="utf-8")


if __name__ == "__main__":
    main()
