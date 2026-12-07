import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]


def cli(*args, raw=None):
    return subprocess.run(
        [sys.executable, "-B", "-m", "locale_origin_diff", *map(str, args)],
        input=raw, cwd=ROOT, capture_output=True, timeout=10, check=False,
    )


class CliTest(unittest.TestCase):
    def test_example_stdout_matches_readme(self):
        result = cli("examples/changed.json")
        example = (ROOT / "README.md").read_text().split("~~~text\n")[1].split("~~~")[0]
        self.assertEqual((result.returncode, result.stdout.decode(), result.stderr), (1, example, b""))

    def test_machine_format_and_exit_from_file_and_stdin(self):
        example = ROOT / "examples/changed.json"
        left = cli("--json", example)
        right = cli("--json", "-", raw=example.read_bytes())
        self.assertEqual((left.returncode, right.returncode, left.stdout), (1, 1, right.stdout))
        parsed = json.loads(left.stdout)
        self.assertEqual(parsed["schema_version"], 1)
        self.assertEqual(sum(parsed["counts"].values()), 5)
        self.assertNotIn(b"Page d", left.stdout)

    def test_unchanged_missing_is_not_a_coverage_claim(self):
        result = cli("examples/unchanged.json", "--json")
        self.assertEqual((result.returncode, result.stderr), (0, b""))
        report = json.loads(result.stdout)
        self.assertEqual(report["rows"][0]["kind"], "unchanged_missing")
        self.assertEqual(report["rows"][1]["before_route"], ["fr"])

    def test_invalid_types_oversize_and_errors_never_echo_payload(self):
        for raw in (b'{"unexpected-private-label": 0}', b"!" * 262_145):
            result = cli("--json", "-", raw=raw)
            self.assertEqual((result.returncode, result.stdout), (2, b""))
            self.assertNotIn(b"unexpected-private-label", result.stderr)
        with TemporaryDirectory() as directory:
            root = Path(directory)
            fifo, symlink = root / "fifo", root / "symlink"
            os.mkfifo(fifo)
            symlink.symlink_to(ROOT / "examples/unchanged.json")
            for path in (fifo, symlink, root, root / "absent"):
                result = cli(path)
                self.assertEqual((result.returncode, result.stdout), (2, b""))
                self.assertNotIn(directory.encode(), result.stderr)
