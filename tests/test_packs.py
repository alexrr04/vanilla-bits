import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import packs  # noqa: E402


def make_pack(root, name="demo", kind="datapacks", version="1.0.0", changelog=None):
    path = root / kind / name
    (path / packs.KINDS[kind]).mkdir(parents=True)
    (path / "pack.mcmeta").write_text(json.dumps({"pack": {"description": "demo"}}))
    (path / "VERSION").write_text(version + "\n")
    (path / "README.md").write_text("# demo\n")
    (path / "CHANGELOG.md").write_text(changelog or f"# Changelog\n\n## {version}\n\n- First version.\n")
    (path / packs.KINDS[kind] / "file.json").write_text("{}")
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
