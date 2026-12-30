"""Round-trip real CSV quoting across the supported encoding/delimiter pairs."""

import csv
import tempfile
import unittest
from pathlib import Path

from tablelens.core import analyze


class ImportMatrixTests(unittest.TestCase):
    def test_multiline_records_keep_physical_line_numbers(self):
        encodings = ("utf-8", "utf-8-sig", "utf-16", "utf-32", "gb18030")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "记录.csv"
            for encoding in encodings:
                for delimiter in (",", ";", "\t", "|"):
                    with self.subTest(encoding=encoding, delimiter=delimiter):
                        first = ["001", "4", f'西{delimiter}门\n"临时"站点']
                        with path.open("w", encoding=encoding, newline="") as stream:
                            writer = csv.writer(stream, delimiter=delimiter)
                            writer.writerow(["编号", "里程", "备注"])
                            writer.writerow(first)  # physical lines 2 and 3
                            writer.writerow([])     # empty physical line 4
                            writer.writerow(first)  # physical lines 5 and 6
                            writer.writerow(["002", "1"])  # line 7 lacks the last field

                        report = analyze(path)
                        self.assertEqual(report["delimiter"], delimiter)
                        self.assertEqual(report["rows"], 3)
                        self.assertEqual(report["affected"], 2)
                        self.assertEqual(report["columns"][0]["kind"], "text")
                        self.assertEqual(report["columns"][1]["numeric"]["mean"], 3)
                        self.assertEqual(report["columns"][2]["missing"], 1)
                        problems = {issue["kind"]: issue for issue in report["issues"]}
                        self.assertEqual(problems["duplicate"]["first"], 2)
                        self.assertEqual(problems["duplicate"]["line"], 5)
                        self.assertEqual(problems["missing"]["line"], 7)
                        self.assertEqual(problems["width"]["line"], 7)
