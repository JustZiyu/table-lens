import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class CommandTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.path = self.folder / "示例.csv"
        self.path.write_text("地点,数量\n北门,3\n南门,\n", encoding="utf-8")

    def cli(self, *args, expected=0):
        proc = subprocess.run(
            [sys.executable, "-m", "tablelens", self.path, *args],
            cwd=Path(__file__).resolve().parents[1],
            capture_output=True, encoding="utf-8", timeout=15,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )
        self.assertEqual(proc.returncode, expected, proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        return proc

    def test_json_pipe_and_strict_exit(self):
        proc = self.cli("--json", "-", "--fail-on-issues", expected=1)
        self.assertEqual(json.loads(proc.stdout)["missing"], 1)
        self.assertIn("需检查", proc.stderr)

    def test_clean_report_exit(self):
        self.path.write_text("站点\t流量\n码头\t14\n", encoding="utf-8")
        proc = self.cli("--delimiter", "tab", "--fail-on-issues")
        self.assertIn("0 行需检查", proc.stdout)

    def test_two_outputs_and_overwrite_guard(self):
        html = self.folder / "report.html"
        data = self.folder / "report.json"
        args = ["--json", data, "--html", html]
        self.cli(*args)
        self.assertIn("TableLens", html.read_text(encoding="utf-8"))
        self.assertEqual(json.loads(data.read_text(encoding="utf-8"))["rows"], 2)
        data.write_text("keep", encoding="utf-8")
        self.cli(*args, expected=2)
        self.assertEqual(data.read_text(encoding="utf-8"), "keep")
        self.cli(*args, "--force")
        self.assertEqual(json.loads(data.read_text(encoding="utf-8"))["affected"], 1)

    def test_source_and_outputs_must_be_distinct(self):
        original = self.path.read_bytes()
        same = self.folder / "same.txt"
        self.cli("--force", "--html", self.path, expected=2)
        self.cli("--force", "--html", same, "--json", same, expected=2)
        self.assertEqual(self.path.read_bytes(), original)
        self.assertFalse(same.exists())

    def test_bad_encoding(self):
        self.cli("--encoding", "unknown-encoding", expected=2)
        self.cli("--encoding", "ascii", expected=2)
