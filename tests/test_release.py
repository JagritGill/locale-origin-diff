from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

from scripts.check_release import verify


class ReleaseTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tree = Path(tmp.name) / "src"
        root = Path(__file__).resolve().parents[1]
        shutil.copytree(root, self.tree, ignore=shutil.ignore_patterns(".git", "__pycache__"))

    def test_exact_public_file_allowlist(self):
        n, links, compiled = verify(self.tree)
        self.assertEqual((n, compiled), (17, 7))
        self.assertGreater(links, 12)
        extra = self.tree / "catalog.local"
        extra.write_text("not listed\n")
        with self.assertRaisesRegex(ValueError, "unexpected public path"):
            verify(self.tree)
        extra.unlink()
        (self.tree / ".gitignore").unlink()
        with self.assertRaisesRegex(ValueError, "missing public paths"):
            verify(self.tree)

    def test_bad_links_obvious_secrets_and_symlinks(self):
        p = self.tree / "README.md"
        original = p.read_text()
        for marker in ("gh" + "p_" + "x" * 36, "/" + "Users/placeholder/nonpublic"):
            p.write_text(original + "\n" + marker + "\n")
            with self.assertRaisesRegex(ValueError, "possible secret or local path"):
                verify(self.tree)
        p.write_text(original + "\n[bad](missing.md)\n")
        with self.assertRaisesRegex(ValueError, "broken local link"):
            verify(self.tree)
        p.unlink()
        p.symlink_to(self.tree / "NOTICE.md")
        with self.assertRaisesRegex(ValueError, "file type"):
            verify(self.tree)
