import json
import re
import tempfile
import unittest
from pathlib import Path

from tablelens import analyze
from tablelens.report import render_html


class ProfileTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "样本.csv"

    def check(self, text, **kwargs):
        self.path.write_text(text, encoding="utf-8")
        return analyze(self.path, **kwargs)

    def test_bad_headers(self):
        for text in ["", "\n", ",h\n1,2", "h, h \n1,2"]:
            with self.subTest(text=text):
                with self.assertRaisesRegex(ValueError, "表头"):
                    self.check(text)

    def test_bad_csv_reports_record_start(self):
        with self.assertRaisesRegex(ValueError, "第 3 行"):
            self.check('a;b\n1;2\n3;"left\nopen\n')

    def test_invalid_separator_and_binary(self):
        for char in ["", '\n', '"', "::"]:
            with self.subTest(char=char):
                with self.assertRaises(ValueError):
                    self.check("a,b", delimiter=char)
        with self.assertRaisesRegex(ValueError, "空字节"):
            self.check("a,b\n1,\x00")

    def test_only_header(self):
        report = self.check("a,b\n")
        self.assertEqual(report["rows"], 0)
        self.assertEqual(report["issues"], [])
        self.assertEqual(report["columns"][0]["kind"], "empty")

    def test_types_and_ragged_rows(self):
        report = self.check(
            "数量,日期,完成,颜色,备用\n"
            "1,2024-02-29,是,蓝,n/a\n"
            "2,2024-03-01,否,绿,null\n"
            "3,2024-03-02,true,99, NaN\n"
            "4,2024-03-03,FALSE,蓝,NA,多余\n"
            "错误,2025-02-29,是,蓝\n"
        )
        self.assertEqual([c["kind"] for c in report["columns"]],
                         ["number", "date", "boolean", "text", "empty"])
        self.assertEqual(report["missing"], 5)
        self.assertEqual(report["affected"], 5)
        self.assertEqual(report["columns"][3]["top"][0], {"value": "蓝", "count": 3})
        self.assertEqual(report["columns"][0]["numeric"]["mean"], 2.5)
        self.assertEqual(report["columns"][0]["numeric"]["median"], 2.5)
        bad = [i for i in report["issues"] if i["kind"] == "type"]
        self.assertEqual([(i["line"], i["column"]) for i in bad], [(6, "数量"), (6, "日期")])
        self.assertEqual([i["actual"] for i in report["issues"] if i["kind"] == "width"], [6, 4])

    def test_numeric_distribution(self):
        report = self.check("n\n-.5\n2\n-7\n3e2\n1\n")
        self.assertEqual(report["issues"], [])
        stats = report["columns"][0]["numeric"]
        self.assertEqual(sum(stats["counts"]), 5)
        self.assertEqual(stats["median"], 1)
        self.assertEqual((stats["edges"][0], stats["edges"][-1]), (-7, 300))
        self.assertEqual(stats["counts"][-1], 1)
        self.assertEqual(stats["counts"][0], 4)

    def test_constant_and_extreme_numbers(self):
        constant = self.check("value\n4\n4\n")["columns"][0]["numeric"]
        self.assertEqual(constant["counts"], [2])
        self.assertEqual(constant["edges"], [4, 4])
        extremes = self.check("value\n-1e308\n1e308\n")
        json.dumps(extremes, allow_nan=False)
        self.assertEqual(extremes["columns"][0]["numeric"]["median"], 0)

    def test_duplicates_use_untrimmed_fields(self):
        report = self.check('a,b\n 1,z\n1,z\n"1",z\n1,z\n')
        self.assertEqual(report["duplicates"], 2)
        self.assertEqual(report["columns"][0]["distinct"], 1)
        self.assertEqual([i["first"] for i in report["issues"]], [3, 3])
        self.assertEqual([i["line"] for i in report["issues"]], [4, 5])

    def test_custom_delimiter(self):
        report = self.check("币种^余额\nCNY^34.5", delimiter="^")
        self.assertEqual(report["delimiter"], "^")
        self.assertEqual(report["columns"][1]["numeric"]["mean"], 34.5)

    def test_untrusted_markup_roundtrips_as_data(self):
        payload = "</script><img src=x onerror=alert(1)>"
        report = self.check(f"{payload},备注\n1,{payload}\n")
        page = render_html(report)
        self.assertNotIn(payload, page)
        self.assertNotIn(self.path.parent.name, page)
        embedded = re.search(r'<script type="application/json" id="data">(.*?)</script>', page)
        self.assertEqual(json.loads(embedded[1]), report)
        self.assertNotIn("innerHTML", page)
        self.assertNotIn("/* CSS */", page)
        self.assertNotIn("/* JS */", page)
