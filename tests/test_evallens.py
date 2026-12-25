import contextlib
import csv
import io
import json
from pathlib import Path
import tempfile
import unittest

from evallens.__main__ import main
from evallens.core import InputError, compare, load_rows, MAX_LINE
from evallens.report import html_page, write_reports

EX = Path(__file__).resolve().parents[1] / "examples"
DEMO = [EX / s for s in ("cases.jsonl", "baseline.jsonl", "candidate.jsonl")]


class Cases(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def put(self, name, data):
        file = self.root / name
        file.write_text(data, encoding="utf-8")
        return file

    def scoring(self, case, prediction):
        ref = self.put("ref", json.dumps(dict(id="case", **case)))
        actual = self.put("run", json.dumps(dict(id="case", output=prediction)))
        return compare(ref, actual, actual)["cases"][0]["candidate"]

    def cli(self, *args):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return main([str(a) for a in args])

    def test_demo_total_and_offsetting_regressions(self):
        result = compare(*DEMO)["summary"]
        self.assertEqual(result["total"], 8)
        self.assertEqual(result["baseline"]["pass"], result["candidate"]["pass"])
        self.assertEqual(result["change"], dict(fixed=3, regressed=3, still_pass=2, still_nonpass=0))
        self.assertEqual(result["candidate"], dict(fail=1, error=1, missing=1, **{"pass": 5}))

    def test_reordered_predictions(self):
        candidate = self.put("rev", "\n".join(reversed(DEMO[2].read_text().splitlines())))
        self.assertEqual(compare(*DEMO), compare(*DEMO[:2], candidate))

    def test_exact_complex_types(self):
        self.assertEqual(self.scoring({"expected": {"a": [1, True]}}, {"a": [1, 1]}), "fail")
        self.assertEqual(self.scoring({"expected": {"a": 1, "b": False}}, {"b": False, "a": 1.0}), "pass")
        self.assertEqual(self.scoring({"expected": [1, 2]}, [2, 1]), "fail")

    def test_exact_null(self):
        self.assertEqual(self.scoring({"expected": None}, None), "pass")

    def test_contains_literal(self):
        rule = {"expected": "a.*b", "rule": "contains"}
        self.assertEqual(self.scoring(rule, "aa.*bc"), "pass")
        self.assertEqual(self.scoring(rule, "axyb"), "fail")
        self.assertEqual(self.scoring(rule, "A.*B"), "fail")
        self.assertEqual(self.scoring(rule, None), "fail")

    def test_numeric_decimal_boundary(self):
        rule = {"expected": 8.10, "rule": "number", "atol": 0.01}
        for output, status in [(8.11, "pass"), (8.09, "pass"), (8.1101, "fail"), ("8.1", "fail"),
                               (True, "fail")]:
            with self.subTest(output=output):
                self.assertEqual(self.scoring(rule, output), status)

    def test_duplicate_ids(self):
        with self.assertRaisesRegex(InputError, "duplicate id"):
            load_rows(self.put("dup", '{"id":"A","output":1}\n{"id":"A","output":2}'))

    def test_nested_duplicate_keys(self):
        with self.assertRaisesRegex(InputError, "duplicate JSON key"):
            load_rows(self.put("dup", '{"id":"A","output":{"x":1,"x":2}}'))

    def test_bad_rows(self):
        for raw in ('[]', '{"id":"A","output":NaN}', '{"id":"A","output":1e999}',
                    '{"id":"A","output":null,"error":"bad"}', '{"id":"A","error":""}',
                    '{"id":"=FORMULA","output":2}', '{"id":"A","output":3,"unexpected":1}',
                    '{"id":"A","output":Infinity}', '{"id":0,"output":2}', '{}'):
            with self.subTest(raw=raw), self.assertRaises(InputError):
                load_rows(self.put("bad", raw))

    def test_invalid_gold_rules(self):
        for spec in ({"rule": "regex", "expected": "x"}, {"expected": 1, "atol": 0},
                     {"rule": "number", "expected": 1, "atol": -1},
                     {"rule": "number", "expected": 1, "atol": True},
                     {"rule": "contains", "expected": ""}, {"rule": "exact"}):
            with self.subTest(spec=spec), self.assertRaises(InputError):
                load_rows(self.put("bad", json.dumps(dict(id="case", **spec))), gold=True)

    def test_blank_file_and_missing(self):
        empty = self.put("empty", "\n  \n")
        with self.assertRaises(InputError):
            load_rows(empty, gold=True)
        self.assertEqual(compare(DEMO[0], empty, empty)["summary"]["candidate"]["missing"], 8)

    def test_unknown_id(self):
        with self.assertRaisesRegex(InputError, "candidate: 1 unknown"):
            compare(*DEMO[:2], self.put("new", '{"id":"other","output":null}'))

    def test_bad_utf8(self):
        path = self.root / "bad"
        path.write_bytes(b'\xff')
        with self.assertRaisesRegex(InputError, "UTF-8"):
            load_rows(path)

    def test_oversized(self):
        with self.assertRaisesRegex(InputError, "byte limits"):
            load_rows(self.put("big", "A" * (MAX_LINE + 1)))

    def test_output_scope(self):
        result = compare(*DEMO)
        out = self.root / "out"
        write_reports(result, out)
        self.assertEqual(json.loads((out / "report.json").read_text()), result)
        with (out / "cases.csv").open(newline="") as src:
            self.assertEqual(list(csv.DictReader(src)), result["cases"])
        page = (out / "index.html").read_text(encoding="utf-8")
        self.assertIn("orders/refund", page)
        self.assertNotIn("<script", page)
        for file in out.iterdir():
            self.assertNotIn("synthetic adapter timeout", file.read_text(encoding="utf-8"))
            self.assertNotIn("Weekdays, 09:00", file.read_text(encoding="utf-8"))

    def test_html_report_facets_and_real_transition_counts(self):
        page = html_page(compare(*DEMO))
        self.assertIn("Same pass count, different cases.", page)
        self.assertIn('for="view-regressed">Regressions<span>3</span>', page)
        self.assertIn('for="view-fixed">Fixes<span>3</span>', page)
        self.assertEqual(page.count('class="case-row regressed"'), 3)
        self.assertEqual(page.count('class="case-row fixed"'), 3)
        self.assertIn("No unchanged nonpassing cases in this preview", page)
        self.assertIn("default-src 'none'", page)

    def test_html_escapes_case_labels(self):
        result = compare(*DEMO)
        result["cases"][0]["id"] = "<img src=x onerror=alert(1)>"
        page = html_page(result)
        self.assertIn("&lt;img src=x onerror=alert(1)&gt;", page)
        self.assertNotIn("<img src=x", page)

    def test_cli_gates(self):
        self.assertEqual(self.cli(*DEMO), 1)
        self.assertEqual(self.cli(*DEMO, "--gate", "none"), 0)
        self.assertEqual(self.cli(DEMO[0], DEMO[1], DEMO[1]), 0)
        self.assertEqual(self.cli(DEMO[0], DEMO[1], DEMO[1], "--gate", "all-pass"), 1)

    def test_refuse_overwrite_even_input(self):
        src = self.put("src", DEMO[0].read_text())
        old = src.read_bytes()
        self.assertEqual(self.cli(src, *DEMO[1:], "--out", src), 2)
        self.assertEqual(src.read_bytes(), old)

    def test_invalid_input_no_report(self):
        out = self.root / "out"
        self.assertEqual(self.cli(*DEMO[:2], self.put("x", "{"), "--out", out), 2)
        self.assertFalse(out.exists())

    def test_data_errors_exit_2(self):
        self.assertEqual(self.cli(*DEMO[:2], self.root / "absent", "--gate", "none"), 2)

    def test_html_preview_limit(self):
        result = compare(*DEMO)
        result["cases"] = result["cases"] * 32
        result["summary"]["total"] = 256
        self.assertIn("Showing 250 of 256", html_page(result))


if __name__ == "__main__":
    unittest.main()
