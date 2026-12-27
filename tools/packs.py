#!/usr/bin/env python3
"""Checks, builds and lists the packs of this repository (Python standard library only).

A pack is a folder `datapacks/<name>/` or `resourcepacks/<name>/` with `pack.mcmeta`, `VERSION` (X.Y.Z),
`MINECRAFT` (one `tested: <Minecraft version>` line per tested version), `README.md` and `CHANGELOG.md` (one `## X.Y.Z` section per version).
Only `pack.mcmeta`, `pack.png`, `data/`, `assets/` and the root `LICENSE` go into the zip, so editing a README never
needs a version bump.

The Minecraft versions a pack supports come from the `min_format`/`max_format` of its `pack.mcmeta`, translated with
`tools/mc_formats.json` (regenerate it with `tools/update_mc_formats.py`). `MINECRAFT` says which versions it was
actually tested on. Both are written into the pack README and the root README table by `packs.py readme`.

    packs.py list                      one line per pack: name, version, folder
    packs.py check                     validates every pack
    packs.py build --out dist          builds <name>-v<version>.zip and a .sha256 file for each pack
    packs.py readme                    rewrites the generated Minecraft support text in the READMEs
    packs.py support [--json]          the Minecraft versions each pack supports and was tested on
    packs.py notes <name>              prints the support line and the changelog section of the current version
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
FORMATS_FILE = Path(__file__).resolve().parent / "mc_formats.json"
FORMAT_KEY = {"datapacks": "data", "resourcepacks": "resource"}  # folder -> key of the format in mc_formats.json
TESTED_RE = re.compile(r"^tested:\s*(\S+)\s*$")
BLOCK_RE = re.compile(r"<!-- minecraft:start -->\n(.*?)\n?<!-- minecraft:end -->", re.S)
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

    @property
    def tested(self):
        """The Minecraft versions in `MINECRAFT` (one `tested:` line each), or None when missing or malformed."""
        path = self.path / "MINECRAFT"
        if not path.is_file():
            return None
        matches = [TESTED_RE.match(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        if not matches or not all(matches) or len({m.group(1) for m in matches}) != len(matches):
            return None
        return [m.group(1) for m in matches]

    def format_range(self):
        """(min, max) major pack format declared in pack.mcmeta, or None when missing or malformed."""
        try:
            meta = json.loads((self.path / "pack.mcmeta").read_text(encoding="utf-8"))["pack"]
        except (OSError, ValueError, KeyError, TypeError):
            return None
        low = format_major(meta.get("min_format", meta.get("pack_format")))
        high = format_major(meta.get("max_format", meta.get("pack_format")))
        return (low, high) if low is not None and high is not None and low <= high else None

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


def format_major(value):
    """A pack format is `121` or `[121, 0]`; only the major number decides compatibility here."""
    if isinstance(value, list) and value:
        value = value[0]
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def load_releases():
    """Minecraft releases with their formats, newest first (tools/mc_formats.json)."""
    return json.loads(FORMATS_FILE.read_text(encoding="utf-8"))["releases"]


def supported_releases(pack, releases):
    """The releases whose format for this kind of pack is inside the declared range, newest first."""
    declared = pack.format_range()
    key = FORMAT_KEY[pack.kind]
    return [r for r in releases if declared and declared[0] <= r[key] <= declared[1]]


def version_span(versions):
    """'26.3 to 26.4.1' for a newest-first list of versions ('26.3' when there is one)."""
    return versions[-1] if len(versions) == 1 else f"{versions[-1]} to {versions[0]}"


def support_line(pack, releases):
    """The one-line statement used in the pack README and in the release notes."""
    low, high = pack.format_range()
    versions = [r["version"] for r in supported_releases(pack, releases)]
    formats = f"{low}" if low == high else f"{low} to {high}"
    kind = "data pack" if pack.kind == "datapacks" else "resource pack"
    tested = ", ".join(pack.tested[:-1]) + " and " + pack.tested[-1] if len(pack.tested) > 1 else pack.tested[0]
    return f"**Minecraft:** {version_span(versions)} ({kind} format {formats}), tested on {tested}."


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


def block(pack, releases):
    return f"<!-- minecraft:start -->\n{support_line(pack, releases)}\n<!-- minecraft:end -->"


def root_cell(pack, releases):
    versions = [r["version"] for r in supported_releases(pack, releases)]
    return f"<!-- mc:{pack.name} -->{version_span(versions)}<!-- /mc:{pack.name} -->"


def root_cell_re(name):
    return re.compile(rf"<!-- mc:{re.escape(name)} -->.*?<!-- /mc:{re.escape(name)} -->")


def check_readmes(pack, releases, err):
    """The generated support text in the pack README and the root README must be current (`packs.py readme`)."""
    readme = pack.path / "README.md"
    if readme.is_file():
        match = BLOCK_RE.search(readme.read_text(encoding="utf-8"))
        if match is None:
            err("README.md needs the generated block <!-- minecraft:start --> ... <!-- minecraft:end -->; "
                "add the two comments and run 'packs.py readme'")
        elif match.group(1) != support_line(pack, releases):
            err("README.md Minecraft support text is out of date; run 'packs.py readme'")
    root_readme = pack.root / "README.md"
    if root_readme.is_file():
        match = root_cell_re(pack.name).search(root_readme.read_text(encoding="utf-8"))
        if match is None:
            err(f"the root README.md table needs the cell {root_cell(pack, releases)}")
        elif match.group(0) != root_cell(pack, releases):
            err("the root README.md Minecraft column is out of date; run 'packs.py readme'")


def update_readmes(root=ROOT):
    """Rewrites the generated support text in every pack README and in the root README; returns changed files."""
    releases, changed = load_releases(), []
    root_readme = root / "README.md"
    root_text = root_readme.read_text(encoding="utf-8") if root_readme.is_file() else None
    for pack in discover(root):
        if pack.format_range() is None or pack.tested is None:
            continue  # `check` reports it
        readme = pack.path / "README.md"
        if readme.is_file():
            old = readme.read_text(encoding="utf-8")
            new = BLOCK_RE.sub(lambda m: block(pack, releases), old)
            if new != old:
                readme.write_text(new, encoding="utf-8")
                changed.append(readme)
        if root_text is not None:
            root_text = root_cell_re(pack.name).sub(lambda m: root_cell(pack, releases), root_text)
    if root_text is not None and root_text != root_readme.read_text(encoding="utf-8"):
        root_readme.write_text(root_text, encoding="utf-8")
        changed.append(root_readme)
    return changed


def support_report(root=ROOT):
    releases = load_releases()
    report = []
    for pack in discover(root):
        low, high = pack.format_range() or (None, None)
        versions = [r["version"] for r in supported_releases(pack, releases)]
        report.append({
            "name": pack.name, "kind": pack.kind, "version": pack.version, "tested": pack.tested,
            "min_format": low, "max_format": high,
            "supported": versions,  # newest first; only releases known to tools/mc_formats.json
        })
    return report


def check_support(pack, releases, err):
    """MINECRAFT and the declared formats must agree with each other and with the known releases."""
    declared = pack.format_range()
    if declared is None:
        err("pack.mcmeta needs integer min_format and max_format (or pack_format) in the \"pack\" object, min <= max")
    if not (pack.path / "MINECRAFT").is_file():
        err("MINECRAFT is missing (a line 'tested: <Minecraft version>' per tested version)")
    elif pack.tested is None:
        err("MINECRAFT must be lines like 'tested: 26.3', one per version, without repeats")
    if declared is None:
        return
    key = FORMAT_KEY[pack.kind]
    known = [r[key] for r in releases]
    if declared[1] > max(known):
        err(f"max_format {declared[1]} is newer than every release in tools/mc_formats.json; "
            "run tools/update_mc_formats.py or lower it")
    if declared[0] < min(known):
        err(f"min_format {declared[0]} is older than every release in tools/mc_formats.json")
    if pack.tested is None:
        return
    for version in pack.tested:
        tested = next((r for r in releases if r["version"] == version), None)
        if tested is None:
            err(f"tested version '{version}' is not in tools/mc_formats.json (releases only; update the table?)")
        elif not declared[0] <= tested[key] <= declared[1]:
            err(f"tested version {version} has format {tested[key]}, outside the declared "
                f"{declared[0]} to {declared[1]}")


def check_pack(pack, releases=None):
    releases = load_releases() if releases is None else releases
    errors = []
    here = pack.path.relative_to(pack.root)

    def err(msg):
        errors.append(f"{here}: {msg}")

    check_support(pack, releases, err)
    if not errors:
        check_readmes(pack, releases, err)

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
    releases = load_releases()
    errors = []
    names = [p.name for p in packs]
    for dup in sorted({n for n in names if names.count(n) > 1}):
        errors.append(f"the pack name '{dup}' is used in more than one folder (release tags would clash)")
    for pack in packs:
        errors += check_pack(pack, releases)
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
    sub.add_parser("readme")
    support = sub.add_parser("support")
    support.add_argument("--json", action="store_true")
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
        if pack.format_range() and pack.tested:
            print(support_line(pack, load_releases()) + "\n")
        print(section)
        return 0
    if args.command == "readme":
        changed = update_readmes()
        print("\n".join(f"updated {f.relative_to(ROOT).as_posix()}" for f in changed) or "readme: already up to date")
        return 0
    if args.command == "support":
        report = support_report()
        if args.json:
            print(json.dumps(report, indent=2))
            return 0
        for row in report:
            span = version_span(row["supported"]) if row["supported"] else "none known"
            print(f"{row['name']} {row['version']}: Minecraft {span}, tested on {', '.join(row['tested'] or [])}")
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
