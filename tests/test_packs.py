import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import packs  # noqa: E402


FORMATS = {"data": (121, 129), "resource": (97, 104)}  # declared by make_pack: 26.3 to 26.4.1


def make_pack(root, name="demo", kind="datapacks", version="1.0.0", changelog=None):
    path = root / kind / name
    (path / packs.KINDS[kind]).mkdir(parents=True)
    key = packs.FORMAT_KEY[kind]
    low, high = FORMATS[key]
    meta = {"pack": {"description": "demo", "min_format": [low, 0], "max_format": [high, 0]}}
    (path / "pack.mcmeta").write_text(json.dumps(meta))
    (path / "VERSION").write_text(version + "\n")
    (path / "MINECRAFT").write_text("tested: 26.3\n")
    (path / "README.md").write_text("# demo\n\n<!-- minecraft:start -->\n<!-- minecraft:end -->\n")
    (path / "CHANGELOG.md").write_text(changelog or f"# Changelog\n\n## {version}\n\n- First version.\n")
    (path / packs.KINDS[kind] / "file.json").write_text("{}")
    pack = packs.Pack(root, kind, path)
    (path / "README.md").write_text(f"# {name}\n\n{packs.block(pack, packs.load_releases())}\n")
    return path


class CheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_valid_pack_and_no_packs(self):
        self.assertEqual(packs.check_all(self.root), [])
        make_pack(self.root)
        make_pack(self.root, name="textures", kind="resourcepacks")
        self.assertEqual(packs.check_all(self.root), [])

    def test_bad_version_and_missing_changelog_section(self):
        make_pack(self.root, version="1.0")
        self.assertTrue(any("VERSION must look like" in e for e in packs.check_all(self.root)))
        (self.root / "datapacks" / "demo" / "VERSION").write_text("1.1.0\n")
        self.assertTrue(any("no '## 1.1.0' section" in e for e in packs.check_all(self.root)))

    def test_invalid_json_and_missing_description(self):
        path = make_pack(self.root)
        (path / "data" / "broken.json").write_text("{")
        (path / "pack.mcmeta").write_text("{}")
        errors = packs.check_all(self.root)
        self.assertTrue(any("broken.json is not valid JSON" in e for e in errors))
        self.assertTrue(any('needs a "pack" object' in e for e in errors))

    def test_same_name_in_both_kinds(self):
        make_pack(self.root, name="same")
        make_pack(self.root, name="same", kind="resourcepacks")
        self.assertTrue(any("more than one folder" in e for e in packs.check_all(self.root)))

    def test_build_is_deterministic_and_complete(self):
        path = make_pack(self.root)
        (self.root / "LICENSE").write_text("MIT")
        (path / "data" / "sub").mkdir()
        (path / "data" / "sub" / "a.mcfunction").write_text("say hi\n")
        pack = packs.discover(self.root)[0]
        zip1, sha1 = packs.build_pack(pack, self.root / "out1")
        zip2, _ = packs.build_pack(pack, self.root / "out2")
        self.assertEqual(zip1.read_bytes(), zip2.read_bytes())
        with zipfile.ZipFile(zip1) as zf:
            self.assertEqual(zf.namelist(), ["LICENSE", "data/file.json", "data/sub/a.mcfunction", "pack.mcmeta"])
        self.assertTrue(sha1.read_text().endswith("  demo-v1.0.0.zip\n"))

    def test_changelog_section(self):
        path = make_pack(self.root, version="1.2.0", changelog="# C\n\n## 1.2.0\n\n- New.\n\n## 1.1.0\n\n- Old.\n")
        self.assertEqual(packs.changelog_section(packs.discover(self.root)[0]), "- New.")
        self.assertTrue(path.exists())


class SupportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.path = make_pack(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def errors(self):
        return packs.check_all(self.root)

    def set_range(self, low, high, tested="26.3"):
        meta = {"pack": {"description": "demo", "min_format": [low, 0], "max_format": [high, 0]}}
        (self.path / "pack.mcmeta").write_text(json.dumps(meta))
        (self.path / "MINECRAFT").write_text(f"tested: {tested}\n")

    def test_valid_support_text(self):
        pack = packs.discover(self.root)[0]
        self.assertEqual(packs.support_line(pack, packs.load_releases()),
                         "**Minecraft:** 26.3 to 26.4.1 (data pack format 121 to 129), tested on 26.3.")

    def test_several_tested_versions(self):
        (self.path / "MINECRAFT").write_text("tested: 26.3\ntested: 26.4\ntested: 26.4.1\n")
        pack = packs.discover(self.root)[0]
        self.assertTrue(packs.support_line(pack, packs.load_releases()).endswith("tested on 26.3, 26.4 and 26.4.1."))
        packs.update_readmes(self.root)
        self.assertEqual(self.errors(), [])
        self.set_range(121, 121, tested="26.3")
        (self.path / "MINECRAFT").write_text("tested: 26.3\ntested: 26.4\n")
        self.assertTrue(any("tested version 26.4 has format 129" in e for e in self.errors()))

    def test_single_version_and_resource_pack_formats(self):
        self.set_range(121, 121)
        pack = packs.discover(self.root)[0]
        self.assertEqual(packs.support_line(pack, packs.load_releases()),
                         "**Minecraft:** 26.3 (data pack format 121), tested on 26.3.")
        resource = packs.Pack(self.root, "resourcepacks", make_pack(self.root, "textures", "resourcepacks"))
        self.assertIn("26.3 to 26.4.1 (resource pack format 97 to 104)", packs.support_line(resource, packs.load_releases()))

    def test_missing_or_malformed_minecraft_file(self):
        (self.path / "MINECRAFT").unlink()
        self.assertTrue(any("MINECRAFT is missing" in e for e in self.errors()))
        (self.path / "MINECRAFT").write_text("26.3\n")
        self.assertTrue(any("must be lines like" in e for e in self.errors()))
        (self.path / "MINECRAFT").write_text("tested: 26.3\ntested: 26.3\n")
        self.assertTrue(any("without repeats" in e for e in self.errors()))

    def test_tested_version_must_be_known_and_inside_the_range(self):
        self.set_range(121, 129, tested="99.9")
        self.assertTrue(any("not in tools/mc_formats.json" in e for e in self.errors()))
        self.set_range(121, 121, tested="26.4")
        self.assertTrue(any("outside the declared" in e for e in self.errors()))

    def test_declared_range_must_exist_in_the_table(self):
        self.set_range(121, 140)
        self.assertTrue(any("newer than every release" in e for e in self.errors()))
        self.set_range(10, 121)
        self.assertTrue(any("older than every release" in e for e in self.errors()))

    def test_formats_must_be_declared_and_ordered(self):
        (self.path / "pack.mcmeta").write_text(json.dumps({"pack": {"description": "demo"}}))
        self.assertTrue(any("needs integer min_format" in e for e in self.errors()))
        self.set_range(129, 121)
        self.assertTrue(any("needs integer min_format" in e for e in self.errors()))

    def test_pack_format_alone_is_one_version(self):
        (self.path / "pack.mcmeta").write_text(json.dumps({"pack": {"description": "demo", "pack_format": 121}}))
        self.assertEqual(self.errors(), ["datapacks/demo: README.md Minecraft support text is out of date; "
                                         "run 'packs.py readme'"])
        packs.update_readmes(self.root)
        self.assertEqual(self.errors(), [])

    def test_readme_must_be_current_and_readme_command_fixes_it(self):
        (self.path / "README.md").write_text("# demo\n")
        self.assertTrue(any("needs the generated block" in e for e in self.errors()))
        (self.path / "README.md").write_text("# demo\n\n<!-- minecraft:start -->\nold\n<!-- minecraft:end -->\n")
        self.assertTrue(any("out of date" in e for e in self.errors()))
        self.assertEqual(packs.update_readmes(self.root), [self.path / "README.md"])
        self.assertEqual(self.errors(), [])
        self.assertEqual(packs.update_readmes(self.root), [])

    def test_root_readme_table(self):
        (self.root / "README.md").write_text("| demo | x |\n")
        self.assertTrue(any("needs the cell" in e for e in self.errors()))
        (self.root / "README.md").write_text("| demo | <!-- mc:demo -->1<!-- /mc:demo --> |\n")
        self.assertTrue(any("Minecraft column is out of date" in e for e in self.errors()))
        packs.update_readmes(self.root)
        self.assertEqual(self.errors(), [])
        self.assertIn("<!-- mc:demo -->26.3 to 26.4.1<!-- /mc:demo -->", (self.root / "README.md").read_text())

    def test_support_report_for_the_update_watcher(self):
        report = packs.support_report(self.root)
        self.assertEqual(report[0]["name"], "demo")
        self.assertEqual((report[0]["min_format"], report[0]["max_format"]), (121, 129))
        self.assertEqual(report[0]["supported"], ["26.4.1", "26.4", "26.3"])
        self.assertEqual(report[0]["tested"], ["26.3"])


class VersionBumpTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "t")
        self.path = make_pack(self.root)
        self.commit("first")
        self.git("branch", "base")

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True)

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def test_unchanged_pack_needs_no_bump(self):
        (self.path / "README.md").write_text("# demo, reworded\n")
        self.commit("docs")
        self.assertEqual(packs.check_versions("base", self.root), [])

    def test_shipped_change_without_bump_fails(self):
        (self.path / "data" / "file.json").write_text('{"a": 1}')
        self.commit("change")
        errors = packs.check_versions("base", self.root)
        self.assertEqual(len(errors), 1)
        self.assertIn("VERSION is still 1.0.0", errors[0])

    def test_shipped_change_with_bump_passes(self):
        (self.path / "data" / "file.json").write_text('{"a": 1}')
        (self.path / "VERSION").write_text("1.0.1\n")
        self.commit("change")
        self.assertEqual(packs.check_versions("base", self.root), [])

    def test_new_pack_passes(self):
        make_pack(self.root, name="another")
        self.commit("new pack")
        self.assertEqual(packs.check_versions("base", self.root), [])


if __name__ == "__main__":
    unittest.main()
