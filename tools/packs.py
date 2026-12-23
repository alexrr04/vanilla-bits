#!/usr/bin/env python3
"""Checks, builds and lists the packs of this repository (Python standard library only).

A pack is a folder `datapacks/<name>/` or `resourcepacks/<name>/` with `pack.mcmeta`, `VERSION` (X.Y.Z),
`README.md` and `CHANGELOG.md` (one `## X.Y.Z` section per version). Only `pack.mcmeta`, `pack.png`, `data/`,
`assets/` and the root `LICENSE` go into the zip, so editing a README never needs a version bump.

    packs.py list                      one line per pack: name, version, folder
    packs.py check                     validates every pack
    packs.py build --out dist          builds <name>-v<version>.zip and a .sha256 file for each pack
    packs.py notes <name>              prints the changelog section of the pack's current version
    packs.py versions --base origin/main
                                       every pack whose shipped files changed since BASE must have a higher VERSION
"""

import argparse
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KINDS = {"datapacks": "data", "resourcepacks": "assets"}  # folder -> directory with the content
SHIPPED = ("pack.mcmeta", "pack.png")  # next to the content directory
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
VERSION_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
ZIP_DATE = (2026, 1, 1, 0, 0, 0)  # fixed, so the same files always give the same zip and hash


class Pack:
    def __init__(self, root, kind, path):
        self.root, self.kind, self.path = root, kind, path
        self.name = path.name

    @property
    def content_dir(self):
        return KINDS[self.kind]

    @property
    def version(self):
        return (self.path / "VERSION").read_text(encoding="utf-8").strip()

    def shipped_files(self):
        files = [self.path / n for n in SHIPPED if (self.path / n).is_file()]
        content = self.path / self.content_dir
        if content.is_dir():
            files += sorted(p for p in content.rglob("*") if p.is_file())
        return files


def discover(root=ROOT):
    packs = []
    for kind in KINDS:
        base = root / kind
        if base.is_dir():
            packs += [Pack(root, kind, p) for p in sorted(base.iterdir()) if p.is_dir()]
    return packs


def parse_version(text):
    match = VERSION_RE.match(text)
    return tuple(int(g) for g in match.groups()) if match else None


def changelog_section(pack):
    """The text under `## <version>` of the pack's CHANGELOG.md, or None."""
    lines = (pack.path / "CHANGELOG.md").read_text(encoding="utf-8").splitlines()
    heading = re.compile(rf"^##\s+v?{re.escape(pack.version)}(\s|$)")
    for i, line in enumerate(lines):
        if heading.match(line):
            body = []
            for nxt in lines[i + 1:]:
                if nxt.startswith("## "):
                    break
                body.append(nxt)
            return "\n".join(body).strip()
    return None


def check_pack(pack):
    errors = []
    here = pack.path.relative_to(pack.root)

    def err(msg):
        errors.append(f"{here}: {msg}")

    if not NAME_RE.match(pack.name):
        err("the folder name must be lowercase letters, digits and dashes")
    for required in ("README.md", "CHANGELOG.md"):
        if not (pack.path / required).is_file():
            err(f"{required} is missing")
    if not (pack.path / "VERSION").is_file():
        err("VERSION is missing")
    elif parse_version(pack.version) is None:
        err(f"VERSION must look like 1.2.3 (got '{pack.version}')")
    elif (pack.path / "CHANGELOG.md").is_file() and not changelog_section(pack):
        err(f"CHANGELOG.md has no '## {pack.version}' section with text")

    meta = pack.path / "pack.mcmeta"
    if not meta.is_file():
        err("pack.mcmeta is missing")
    else:
        try:
            data = json.loads(meta.read_text(encoding="utf-8"))
        except ValueError as exc:
            err(f"pack.mcmeta is not valid JSON: {exc}")
        else:
            if not isinstance(data.get("pack"), dict) or "description" not in data["pack"]:
                err('pack.mcmeta needs a "pack" object with a "description"')
    if not (pack.path / pack.content_dir).is_dir():
        err(f"the '{pack.content_dir}/' folder is missing")
    for json_file in sorted((pack.path / pack.content_dir).rglob("*.json")):
        try:
            json.loads(json_file.read_text(encoding="utf-8"))
        except ValueError as exc:
            err(f"{json_file.relative_to(pack.path)} is not valid JSON: {exc}")
    return errors


def check_all(root=ROOT):
    packs = discover(root)
    errors = []
    names = [p.name for p in packs]
    for dup in sorted({n for n in names if names.count(n) > 1}):
        errors.append(f"the pack name '{dup}' is used in more than one folder (release tags would clash)")
    for pack in packs:
        errors += check_pack(pack)
    return errors


def build_pack(pack, out):
    """Writes <name>-v<version>.zip and its .sha256 into `out`; returns both paths."""
    out.mkdir(parents=True, exist_ok=True)
    zip_path = out / f"{pack.name}-v{pack.version}.zip"
    files = pack.shipped_files()
    license_file = pack.root / "LICENSE"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        entries = [(f.relative_to(pack.path).as_posix(), f) for f in files]
        if license_file.is_file():
            entries.append(("LICENSE", license_file))
        for arcname, f in sorted(entries):
            info = zipfile.ZipInfo(arcname, ZIP_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, f.read_bytes())
    digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    sha_path = zip_path.with_name(zip_path.name + ".sha256")
    sha_path.write_text(f"{digest}  {zip_path.name}\n", encoding="utf-8")
    return zip_path, sha_path


def git(root, *args):
    result = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    return result.returncode, result.stdout.strip(), result.stderr.strip()


def check_versions(base, root=ROOT):
    """Every pack whose shipped files differ from BASE (merge base) needs a higher VERSION than BASE had."""
    code, merge_base, stderr = git(root, "merge-base", base, "HEAD")
    if code:
        return [f"cannot find the merge base with {base}: {stderr}"]
    errors = []
    for pack in discover(root):
        rel = pack.path.relative_to(root).as_posix()
        shipped = [f"{rel}/{n}" for n in SHIPPED] + [f"{rel}/{pack.content_dir}"]
        code, diff, _ = git(root, "diff", "--name-only", merge_base, "HEAD", "--", *shipped)
        if not diff:
            continue
        code, old_text, _ = git(root, "show", f"{merge_base}:{rel}/VERSION")
        if code:  # not on the base branch yet: a new pack
            continue
        old, new = parse_version(old_text), parse_version(pack.version)
        if old is None or new is None or new <= old:
            errors.append(f"{rel} changed since {base} but VERSION is still {pack.version} "
                          f"(it was {old_text}): bump it and add a section to CHANGELOG.md")
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    sub.add_parser("check")
    build = sub.add_parser("build")
    build.add_argument("--out", default="dist")
    notes = sub.add_parser("notes")
    notes.add_argument("name")
    versions = sub.add_parser("versions")
    versions.add_argument("--base", required=True)
    args = parser.parse_args(argv)

    if args.command == "list":
        for pack in discover():
            print(f"{pack.name} {pack.version} {pack.path.relative_to(ROOT).as_posix()}")
        return 0
    if args.command == "notes":
        pack = next((p for p in discover() if p.name == args.name), None)
        section = changelog_section(pack) if pack else None
        if not section:
            print(f"no changelog section for '{args.name}'", file=sys.stderr)
            return 1
        print(section)
        return 0
    if args.command == "build":
        errors = check_all()
        if errors:
            print("\n".join(errors), file=sys.stderr)
            return 1
        for pack in discover():
            zip_path, _ = build_pack(pack, Path(args.out))
            print(zip_path)
        return 0

    errors = check_all() if args.command == "check" else check_versions(args.base)
    if errors:
        print("\n".join(f"ERROR: {e}" for e in errors), file=sys.stderr)
        return 1
    print(f"{args.command}: OK ({len(discover())} pack(s))")
    return 0


if __name__ == "__main__":
    sys.exit(main())
